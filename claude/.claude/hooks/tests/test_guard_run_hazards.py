#!/usr/bin/env python3
"""Behaviour tests for guard-run-hazards.py, driven through its stdin/stdout contract.

Run: python3 ~/.claude/hooks/tests/test_guard_run_hazards.py
"""

import json
import os
import subprocess
import sys

HOOK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "guard-run-hazards.py")


def decision(command, background=False, runtime="claude"):
    if runtime == "cursor":
        # Shape captured from Cursor's hook log: `timeout` is sent only for a blocking call.
        tool_input = {"command": command, "cwd": ""}
        if not background:
            tool_input["timeout"] = 30000
        payload = json.dumps({"tool_name": "Shell", "tool_input": tool_input,
                              "hook_event_name": "preToolUse", "cursor_version": "3.32.4"})
    elif runtime == "skill":
        # A skill's inline shell (PreSkillShellCommand) carries no background flag.
        payload = json.dumps({"hook_event_name": "PreSkillShellCommand", "tool_name": "Bash",
                              "tool_input": {"command": command}, "command_name": "test-skill",
                              "command_source": "userSettings", "invoked_by": "user"})
    else:
        tool_input = {"command": command}
        if background and runtime == "claude":
            tool_input["run_in_background"] = True
        payload = json.dumps({"tool_name": "Bash", "tool_input": tool_input})
    args = [sys.executable, HOOK] + (["--runtime", "codex"] if runtime == "codex" else [])
    out = subprocess.run(args, input=payload, capture_output=True, text=True).stdout
    if not out.strip():
        return "allow"
    return json.loads(out)["hookSpecificOutput"]["permissionDecision"]


# (name, command, run_in_background)
DENY = [
    ("foreground commit", 'git commit -m "fix: x"', False),
    ("foreground commit after add", "git add a.swift && git commit -F msg.txt", False),
    ("foreground commit with -C", "git -C ../wt commit --amend --no-edit", False),
    ("foreground commit with a heredoc message", "git commit -F - <<'EOF'\nfix: x\nEOF", False),
    ("shell timeout around a backgrounded commit", "timeout 600 git commit -m x", True),
    ("pkill -f on xcodebuild", "pkill -f xcodebuild", False),
    ("pkill on the test script", "pkill -f 'test-ios.sh --only-testing'", False),
    ("killall simulator tooling", "killall -9 simctl", False),
    ("pgrep piped to xargs kill", "pgrep -f xcodebuild | xargs kill", False),
    ("kill of a pgrep substitution", "kill $(pgrep -f test-catalyst)", False),
    ("test script piped to tail", "./scripts/test-ios.sh --only-testing MainTests/Foo 2>&1 | tail -40", False),
    ("pre-pr gate piped to grep", "./scripts/check-pre-pr.sh | grep -E 'FAIL|PASS'", False),
    ("cargo test piped to head", "cd core && cargo test -p shared_core | head -100", False),
    ("xcodebuild test piped to tail", "xcodebuild -scheme Main test | tail", False),
    ("backgrounded verification still piped", "./scripts/test-rust.sh | tail -5", True),
    ("python test file piped", "python3 -I tests/test_guard_run_hazards.py | tail -3", False),
]

ALLOW = [
    ("backgrounded commit", 'git commit -m "fix: x"', True),
    ("commit message text in a heredoc to a file", "cat > msg.txt <<'EOF'\nrun git commit later\nEOF", False),
    ("git log mentioning commit", "git log -1 --format=%H", False),
    ("git status", "git status --short", False),
    ("kill by captured pid", "kill 12345", False),
    ("pkill of an unrelated process", "pkill -f my-dev-server", False),
    ("pgrep that only lists", "pgrep -fl xcodebuild", False),
    ("test run redirected to a log", "./scripts/test-ios.sh > /tmp/run.log 2>&1; echo \"EXIT=$?\" >> /tmp/run.log", False),
    ("grep over the log afterwards", "grep -E 'EXIT=|Failed' /tmp/run.log | tail -20", False),
    ("pipefail set first", "set -o pipefail; ./scripts/test-ios.sh | tail -40", False),
    ("PIPESTATUS read", "./scripts/test-rust.sh | tail; echo ${PIPESTATUS[0]}", False),
    ("non-verification pipe", "git diff --stat | tail -5", False),
    ("test script without a pipe", "./scripts/find-tests.sh Reader", False),
    ("cargo build piped", "cargo build 2>&1 | tail", False),
    ("test-script name inside a printf argument", "printf '%s' 'run ./scripts/test-ios.sh' | python3 parse.py | cut -c1-90", False),
    ("grep for a test-script name", "git log --oneline | grep test-ios.sh", False),
]


# Codex and Cursor do not kill a long command (Codex hands back a session, Cursor
# moves it to the background), so only the shell-timeout form of the commit rule
# applies there.
NON_KILLING_ALLOW = [
    ("foreground commit", 'git commit -m "fix: x"'),
    ("foreground commit after add", "git add a.swift && git commit -F msg.txt"),
    ("commit with a heredoc message", "git commit -F - <<'EOF'\nfix: x\nEOF"),
]
FOREGROUND_COMMIT_CASES = {name for name, _ in NON_KILLING_ALLOW} | {
    "foreground commit with -C", "foreground commit with a heredoc message"}


def expectations():
    """(runtime, name, command, background, expected) for every case."""
    for name, command, background in DENY:
        yield "claude", name, command, background, "deny"
        yield "skill", name, command, background, "deny"
        if name not in FOREGROUND_COMMIT_CASES:
            yield "cursor", name, command, background, "deny"
            yield "codex", name, command, background, "deny"
    for name, command, background in ALLOW:
        yield "claude", name, command, background, "allow"
        yield "cursor", name, command, background, "allow"
        # An inline commit cannot be backgrounded, so the one backgrounded allow turns to deny.
        yield "skill", name, command, background, "deny" if background else "allow"
        if not background:
            yield "codex", name, command, background, "allow"
    for name, command in NON_KILLING_ALLOW:
        yield "cursor", name, command, False, "allow"
        yield "codex", name, command, False, "allow"


def main():
    failures = 0
    cases = list(expectations())
    for runtime, name, command, background, expected in cases:
        got = decision(command, background, runtime)
        if got != expected:
            failures += 1
            print(f"FAIL {runtime} {expected:5} [{name}] got {got}: {command!r}")
    # A malformed payload must fail open.
    out = subprocess.run([sys.executable, HOOK], input="not json", capture_output=True, text=True).stdout
    if out.strip():
        failures += 1
        print("FAIL malformed payload produced output")
    total = len(cases) + 1
    print(f"{total - failures}/{total} passed")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
