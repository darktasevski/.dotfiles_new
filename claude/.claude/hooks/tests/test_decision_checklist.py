#!/usr/bin/env python3
"""Behaviour tests for decision-checklist.py, driven through its stdin/stdout contract.

Every case runs the hook as a subprocess with TMPDIR pointed at a private fixture
root, so hold markers from real sessions cannot release a case.
Run: python3 ~/.claude/hooks/tests/test_decision_checklist.py
"""

import json
import os
import subprocess
import sys
import tempfile

HOOK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "decision-checklist.py")


def run(tool_name, tool_input, tmpdir, mode="inject", transcript=None, session="s1"):
    payload = {"tool_name": tool_name, "tool_input": tool_input, "session_id": session}
    if transcript:
        payload["transcript_path"] = transcript
    env = dict(os.environ, TMPDIR=tmpdir)
    out = subprocess.run([sys.executable, HOOK, "--mode", mode], input=json.dumps(payload),
                         capture_output=True, text=True, env=env).stdout
    if not out.strip():
        return "pass"
    output = json.loads(out)["hookSpecificOutput"]
    if output.get("permissionDecision") == "deny":
        return "deny"
    return "inject" if output.get("additionalContext") else "pass"


def transcript(root, name, prompt_id):
    path = os.path.join(root, name)
    with open(path, "w") as handle:
        handle.write(json.dumps({"type": "user", "promptId": prompt_id, "uuid": "u",
                                 "message": {"content": "do the thing"}}) + "\n")
        handle.write(json.dumps({"type": "assistant", "message": {"content": []}}) + "\n")
    return path


WRAP_ASK = {"recap": "r", "ask": "Which?", "actions": [{"label": "A"}]}
QUESTION = {"questions": [{"question": "q?", "options": []}]}
BRIEF = {"initiation": "own_initiative", "title": "t", "prompt": "do X"}


def cases(root):
    turn1 = transcript(root, "t1.jsonl", "p1")
    turn2 = transcript(root, "t2.jsonl", "p2")
    return [
        ("inject: AskUserQuestion", run("AskUserQuestion", QUESTION, root), "inject"),
        ("inject: wrap_up with an ask", run("mcp__ccd_turn__wrap_up", WRAP_ASK, root), "inject"),
        ("recap-only wrap_up presents nothing", run("mcp__ccd_turn__wrap_up", {"recap": "r"}, root), "pass"),
        ("inject: start_session brief", run("mcp__ccd_session__start_session", BRIEF, root), "inject"),
        ("title-only offer carries no brief",
         run("mcp__ccd_session__start_session", {"initiation": "offer", "title": "t"}, root), "pass"),
        ("proposal_id start replays a checked brief",
         run("mcp__ccd_session__start_session", {"proposal_id": "task_1"}, root), "pass"),
        ("inject: hand_off brief",
         run("mcp__ccd_session__hand_off_to_session", {"title": "t", "remaining_plan": "p"}, root), "inject"),
        ("unrelated tool", run("Bash", {"command": "ls"}, root), "pass"),
        ("probe marker always denies",
         run("Bash", {"command": "echo HOOK-PROBE"}, root), "deny"),
        ("deny: first decision of a turn is held",
         run("AskUserQuestion", QUESTION, root, "deny", turn1), "deny"),
        ("deny: the retry in the same turn passes",
         run("AskUserQuestion", QUESTION, root, "deny", turn1), "pass"),
        ("deny: a different decision tool in the same turn passes",
         run("mcp__ccd_turn__wrap_up", WRAP_ASK, root, "deny", turn1), "pass"),
        ("deny: a brief has its own hold in the same turn",
         run("mcp__ccd_session__start_session", BRIEF, root, "deny", turn1), "deny"),
        ("deny: the next turn is held again",
         run("AskUserQuestion", QUESTION, root, "deny", turn2), "deny"),
        ("deny: another session's turn is independent",
         run("AskUserQuestion", QUESTION, root, "deny", turn1, session="s2"), "deny"),
        ("deny without a transcript falls back to inject",
         run("AskUserQuestion", QUESTION, root, "deny"), "inject"),
    ]


def main():
    failures = 0
    with tempfile.TemporaryDirectory() as root:
        for name, got, want in cases(root):
            ok = got == want
            failures += not ok
            print(f"{'ok  ' if ok else 'FAIL'} {name}: got {got}, want {want}")
    print(f"{failures} failure(s)")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
