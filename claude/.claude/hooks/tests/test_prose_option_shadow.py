#!/usr/bin/env python3
"""Behaviour tests for prose-option-shadow.py, driven through its stdin/stdout contract.

Each case runs the hook as a subprocess against a fake `claude` that records its call
and answers from FAKE_ANSWER, so no case reaches the network.
Run: python3 ~/.claude/hooks/tests/test_prose_option_shadow.py
"""

import json
import os
import stat
import subprocess
import sys
import tempfile

HOOK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "prose-option-shadow.py")

FAKE_CLAUDE = """#!/usr/bin/env python3
import json, os, sys
with open(os.environ["FAKE_CALLS"], "a") as handle:
    handle.write(json.dumps({"argv": sys.argv[1:], "stdin": sys.stdin.read(), "cwd": os.getcwd()}) + "\\n")
answer = os.environ.get("FAKE_ANSWER", "no")
if answer == "garbage":
    print("not json")
else:
    print(json.dumps({"result": answer, "total_cost_usd": 0.00035}))
"""

OPTIONS = "We could add a retry, or move the call after init. Which do you prefer?"


def user(prompt_id, content="do the thing", **extra):
    entry = {"type": "user", "uuid": f"u-{prompt_id}", "message": {"content": content}, **extra}
    if prompt_id:
        entry["promptId"] = prompt_id
    return entry


def tool_result(prompt_id):
    return user(prompt_id, [{"type": "tool_result", "tool_use_id": "t", "content": "ok"}])


def assistant(*tool_uses, text=None):
    content = [{"type": "tool_use", "id": "t", "name": name, "input": tool_input}
               for name, tool_input in tool_uses]
    if text:
        content.append({"type": "text", "text": text})
    return {"type": "assistant", "uuid": "a", "message": {"content": content}}


ASK = ("AskUserQuestion", {"questions": [{"question": "q?", "options": []}]})
WRAP_ASK = ("mcp__ccd_turn__wrap_up", {"recap": "r", "ask": "Which?", "actions": [{"label": "A"}]})
WRAP_RECAP = ("mcp__ccd_turn__wrap_up", {"recap": "r"})
BASH = ("Bash", {"command": "ls"})


class Fixture:
    def __init__(self, root):
        self.root = root
        self.claude = os.path.join(root, "claude")
        with open(self.claude, "w") as handle:
            handle.write(FAKE_CLAUDE)
        os.chmod(self.claude, os.stat(self.claude).st_mode | stat.S_IXUSR)
        self.count = 0

    def run(self, entries, text=OPTIONS, answer="no", entrypoint="claude-desktop",
            prompt_id=None, transcript=True, **payload_extra):
        self.count += 1
        case = os.path.join(self.root, f"case{self.count}")
        os.makedirs(case)
        payload = {"session_id": "s1", "hook_event_name": "Stop", "stop_hook_active": False,
                   "last_assistant_message": text, **payload_extra}
        if prompt_id:
            payload["prompt_id"] = prompt_id
        if transcript:
            payload["transcript_path"] = os.path.join(case, "t.jsonl")
            with open(payload["transcript_path"], "w") as handle:
                handle.writelines(json.dumps(entry) + "\n" for entry in entries)
        env = dict(os.environ, PROSE_OPTION_SHADOW_CLAUDE=self.claude,
                   PROSE_OPTION_SHADOW_LOG=os.path.join(case, "logs", "shadow.jsonl"),
                   FAKE_CALLS=os.path.join(case, "calls.jsonl"), FAKE_ANSWER=answer,
                   CLAUDE_CODE_ENTRYPOINT=entrypoint)
        proc = subprocess.run([sys.executable, HOOK], input=json.dumps(payload),
                              capture_output=True, text=True, env=env)
        return Result(case, proc)


class Result:
    def __init__(self, case, proc):
        self.stdout = proc.stdout
        self.returncode = proc.returncode
        self.log = read_lines(os.path.join(case, "logs", "shadow.jsonl"))
        self.calls = read_lines(os.path.join(case, "calls.jsonl"))

    @property
    def outcome(self):
        """'skip' (no model call, no log line) or the logged verdict."""
        if self.stdout or self.returncode:
            return f"printed or failed: {self.stdout!r} rc={self.returncode}"
        if not self.log and not self.calls:
            return "skip"
        if len(self.log) != 1 or len(self.calls) != 1:
            return f"log={len(self.log)} calls={len(self.calls)}"
        return self.log[0]["verdict"]


def read_lines(path):
    if not os.path.isfile(path):
        return []
    with open(path) as handle:
        return [json.loads(line) for line in handle if line.strip()]


def flag_value(argv, flag):
    index = argv.index(flag) if flag in argv else -1
    return argv[index + 1] if 0 <= index < len(argv) - 1 else None


def cases(fx):
    prior_turn = [user("p0"), assistant(ASK), tool_result("p0")]
    plain_turn = prior_turn + [user("p1"), assistant(BASH), tool_result("p1"), assistant(text=OPTIONS)]

    judged = fx.run(plain_turn, answer="yes")
    record = judged.log[0] if judged.log else {}
    call = judged.calls[0] if judged.calls else {"argv": [], "stdin": ""}
    argv = call["argv"]
    seeded = fx.run(plain_turn, prompt_id="p1-from-input")
    long_text = "x" * 7000 + "TAIL"
    long_call = fx.run(plain_turn, text=long_text).calls

    return [
        ("a turn with no decision call is judged and logged", judged.outcome, "yes"),
        ("a 'no' verdict is logged", fx.run(plain_turn, answer="no").outcome, "no"),
        ("answer case and trailing period are normalised", fx.run(plain_turn, answer=" Yes.").outcome, "yes"),
        ("an answer that is not yes or no logs error", fx.run(plain_turn, answer="maybe").outcome, "error"),
        ("unparseable detector output logs error", fx.run(plain_turn, answer="garbage").outcome, "error"),
        ("the log line names session, turn, verdict and latency",
         sorted(k for k in record if k in ("session", "turn", "verdict", "latency_ms")),
         ["latency_ms", "session", "turn", "verdict"]),
        ("the turn is read from the transcript", record.get("turn"), "p1"),
        ("the hook input's prompt_id names the turn", seeded.log[0]["turn"] if seeded.log else None,
         "p1-from-input"),
        ("the detector call is the measured one",
         [flag_value(argv, flag) for flag in ("--model", "--tools", "--setting-sources", "--output-format")]
         + [flag in argv for flag in ("-p", "--strict-mcp-config", "--no-session-persistence")],
         ["haiku", "", "", "json", True, True, True]),
        ("the system prompt asks for one word, yes or no",
         "Reply with exactly one word, yes or no." in (flag_value(argv, "--system-prompt") or ""), True),
        ("only the final message is sent, wrapped as data",
         call["stdin"], f"<message>\n{OPTIONS}\n</message>"),
        ("a long message is cut to its last 6,000 characters",
         len(long_call[0]["stdin"]) if long_call else None,
         len("<message>\n\n</message>") + 6000),
        ("the detector runs outside the project directory",
         os.path.realpath(call.get("cwd", "")) == os.path.realpath(tempfile.gettempdir()), True),

        ("skip: stop_hook_active", fx.run(plain_turn, stop_hook_active=True).outcome, "skip"),
        ("skip: headless claude -p", fx.run(plain_turn, entrypoint="sdk-cli").outcome, "skip"),
        ("judged: interactive CLI", fx.run(plain_turn, entrypoint="cli").outcome, "no"),
        ("skip: empty final message", fx.run(plain_turn, text="  \n").outcome, "skip"),
        ("skip: no transcript", fx.run(plain_turn, transcript=False).outcome, "skip"),
        ("skip: transcript without a user turn", fx.run([assistant(BASH)]).outcome, "skip"),
        ("skip: the turn asked through AskUserQuestion",
         fx.run(prior_turn + [user("p1"), assistant(ASK), tool_result("p1"),
                              assistant(text=OPTIONS)]).outcome, "skip"),
        ("skip: the turn ended with a wrap_up ask",
         fx.run(prior_turn + [user("p1"), assistant(BASH), tool_result("p1"),
                              assistant(WRAP_ASK)]).outcome, "skip"),
        ("judged: a recap-only wrap_up decides nothing",
         fx.run(prior_turn + [user("p1"), assistant(WRAP_RECAP)]).outcome, "no"),
        ("judged: a decision call in an earlier turn does not count",
         fx.run(prior_turn + [user("p1"), assistant(text=OPTIONS)]).outcome, "no"),
        ("judged: a subagent's decision call does not count",
         fx.run(prior_turn + [user("p1"), dict(assistant(ASK), isSidechain=True)]).outcome, "no"),
        ("skip: legacy transcript, decision call this turn",
         fx.run([user(None), assistant(BASH), tool_result(None), assistant(ASK)]).outcome, "skip"),
        ("judged: legacy transcript, decision call only in the earlier turn",
         fx.run([user(None), assistant(ASK), tool_result(None), user(None),
                 assistant(text=OPTIONS)]).outcome, "no"),
        ("judged: legacy meta entries do not open a turn",
         fx.run([user(None), assistant(BASH), user(None, isMeta=True),
                 assistant(text=OPTIONS)]).outcome, "no"),
        ("skip: legacy meta entry inside a turn that asked",
         fx.run([user(None), assistant(ASK), user(None, isMeta=True),
                 assistant(text=OPTIONS)]).outcome, "skip"),
    ]


def main():
    failures = 0
    with tempfile.TemporaryDirectory() as root:
        for name, got, want in cases(Fixture(root)):
            ok = got == want
            failures += not ok
            print(f"{'ok  ' if ok else 'FAIL'} {name}: got {got!r}, want {want!r}")
    print(f"{failures} failure(s)")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
