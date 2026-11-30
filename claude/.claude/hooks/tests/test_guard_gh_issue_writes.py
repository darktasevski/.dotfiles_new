#!/usr/bin/env python3
"""Behaviour tests for guard-gh-issue-writes.py, driven through its stdin/stdout contract.

Every case runs the hook as a subprocess with TMPDIR pointed at a private
fixture root, so a real gh-issues run on this machine cannot unlock a case.
Run: python3 ~/.claude/hooks/tests/test_guard_gh_issue_writes.py
"""

import json
import os
import subprocess
import sys
import tempfile
import time

HOOK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "guard-gh-issue-writes.py")


SKILL_FIELDS = {"hook_event_name": "PreSkillShellCommand", "command_name": "test-skill",
                "command_source": "userSettings", "invoked_by": "user"}


def decision(command, tmpdir, event="PreToolUse"):
    payload = {"tool_name": "Bash", "tool_input": {"command": command}}
    if event == "PreSkillShellCommand":
        payload.update(SKILL_FIELDS)
    payload = json.dumps(payload)
    env = dict(os.environ, TMPDIR=tmpdir)
    out = subprocess.run([sys.executable, HOOK], input=payload, capture_output=True, text=True, env=env).stdout
    if not out.strip():
        return "allow"
    return json.loads(out)["hookSpecificOutput"]["permissionDecision"]


DENY = [
    ("plain create", "gh issue create -R o/r --title x --body y"),
    ("create inside a command substitution",
     'u1=$(gh issue create --repo o/r --label tooling --title "t" --body-file pr1.md)'),
    ("explicit POST to sub_issues", "gh api -X POST repos/o/r/issues/3158/sub_issues -F sub_issue_id=5"),
    ("implicit POST (fields) with a variable owner/repo",
     "gh api repos/$R/issues/3158/sub_issues -F sub_issue_id=$id --jq .number"),
    ("native blocker link by hand", "gh issue edit 5 -R o/r --add-blocked-by 3"),
    ("edit inside a for loop", "for n in 1 2; do gh issue edit $n --add-label x; done"),
    ("comment", "gh issue comment 3158 --repo o/r --body-file c.md"),
    ("label create", "gh label create tier-5 -R o/r"),
    ("graphql mutation", "gh api graphql -f query='mutation { addSubIssue(input: {}) { clientMutationId } }'"),
    ("PATCH a milestone", "gh api -X PATCH repos/o/r/milestones/13 -f state=open"),
]

ALLOW = [
    ("view", "gh issue view 5 --json title"),
    ("list", "gh issue list -R o/r --state open --limit 10"),
    ("explicit GET with a query field", "gh api -X GET 'repos/o/r/milestones?state=all' -f per_page=100"),
    ("api read with no fields", "gh api repos/o/r/issues/3158/sub_issues --jq '[.[].number]'"),
    ("graphql query", "gh api graphql -f query='query { viewer { login } }'"),
    ("pr create is not an issue write", "gh pr create --base develop --title t --body-file b.md"),
    ("issue text inside a heredoc is data",
     "cat > notes.md <<'EOF'\nrun gh issue create -R o/r later\nEOF\necho done"),
    ("skill command reading its title from the run dir",
     'gh issue edit 5 -R o/r --title "$(cat /tmp/gh-issues-run.AbC123/title-5.txt)"'),
]


def main():
    failures = 0
    with tempfile.TemporaryDirectory() as root:
        # A skill's inline shell (PreSkillShellCommand) must get the same answer as a Bash call.
        for event in ("PreToolUse", "PreSkillShellCommand"):
            for name, command in DENY:
                got = decision(command, root, event)
                ok = got == "deny"
                failures += not ok
                print(f"{'PASS' if ok else 'FAIL'} {event} deny: {name} (got {got})")
            for name, command in ALLOW:
                got = decision(command, root, event)
                ok = got == "allow"
                failures += not ok
                print(f"{'PASS' if ok else 'FAIL'} {event} allow: {name} (got {got})")

        # An active skill run unlocks the same raw write; a stale one does not.
        run = os.path.join(root, "gh-issues-run.Fixt01")
        os.makedirs(run)
        ledger = os.path.join(run, "ledger.md")
        with open(ledger, "w") as handle:
            handle.write("- 5 blocked-by 3: pending\n")
        write = "gh issue edit 5 -R o/r --add-blocked-by 3"
        got = decision(write, root)
        ok = got == "allow"
        failures += not ok
        print(f"{'PASS' if ok else 'FAIL'} allow: write during an active gh-issues run (got {got})")
        stale = time.time() - 2 * 60 * 60
        os.utime(ledger, (stale, stale))
        got = decision(write, root)
        ok = got == "deny"
        failures += not ok
        print(f"{'PASS' if ok else 'FAIL'} deny: a ledger older than an hour unlocks nothing (got {got})")

    print(f"\n{failures} failure(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
