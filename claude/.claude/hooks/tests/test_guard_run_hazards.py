#!/usr/bin/env python3
"""Behaviour tests for guard-run-hazards.py, driven through its stdin/stdout contract.

Run: python3 ~/.claude/hooks/tests/test_guard_run_hazards.py
"""

import json
import os
import subprocess
import sys

HOOK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "guard-run-hazards.py")


def decision(command, background=False):
    tool_input = {"command": command}
    if background:
        tool_input["run_in_background"] = True
    payload = json.dumps({"tool_name": "Bash", "tool_input": tool_input})
    out = subprocess.run([sys.executable, HOOK], input=payload, capture_output=True, text=True).stdout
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
]


def main():
    failures = 0
    for name, command, background in DENY:
        got = decision(command, background)
        if got != "deny":
            failures += 1
            print(f"FAIL deny  [{name}] got {got}: {command!r}")
    for name, command, background in ALLOW:
        got = decision(command, background)
        if got != "allow":
            failures += 1
            print(f"FAIL allow [{name}] got {got}: {command!r}")
    # A malformed payload must fail open.
    out = subprocess.run([sys.executable, HOOK], input="not json", capture_output=True, text=True).stdout
    if out.strip():
        failures += 1
        print("FAIL malformed payload produced output")
    total = len(DENY) + len(ALLOW) + 1
    print(f"{total - failures}/{total} passed")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
