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

        failures += close_cases(root)

    print(f"\n{failures} failure(s)")
    return 1 if failures else 0


STUB_GH = '''#!/bin/sh
# Test double for gh: logs its arguments, then answers `issue view --json subIssues`.
printf '%s\\n' "$*" >> "$GH_STUB_LOG"
[ "${GH_STUB_EXIT:-0}" = 0 ] || { echo "gh: Not Found (HTTP 404)" >&2; exit "$GH_STUB_EXIT"; }
printf '%s\\n' "$GH_STUB_BODY"
'''


def close_decision(command, root, open_children, closed_children=(), gh_exit=0, active_run=False):
    """Runs the hook with a stub gh on PATH; returns (decision, reason, gh calls)."""
    stub_dir = os.path.join(root, "stub-bin")
    os.makedirs(stub_dir, exist_ok=True)
    stub = os.path.join(stub_dir, "gh")
    with open(stub, "w") as handle:
        handle.write(STUB_GH)
    os.chmod(stub, 0o755)
    log = os.path.join(root, "gh-calls.log")
    if os.path.exists(log):
        os.remove(log)
    nodes = [{"number": n, "state": "OPEN"} for n in open_children]
    nodes += [{"number": n, "state": "CLOSED"} for n in closed_children]
    tmpdir = os.path.join(root, "close-tmp")
    os.makedirs(tmpdir, exist_ok=True)
    ledger = os.path.join(tmpdir, "gh-issues-run.Close1", "ledger.md")
    if active_run:
        os.makedirs(os.path.dirname(ledger), exist_ok=True)
        with open(ledger, "w") as handle:
            handle.write("#5 close pending\n")
    elif os.path.exists(ledger):
        os.remove(ledger)
    env = dict(os.environ, TMPDIR=tmpdir, PATH=stub_dir + os.pathsep + os.environ["PATH"],
               GH_STUB_LOG=log, GH_STUB_EXIT=str(gh_exit),
               GH_STUB_BODY=json.dumps({"subIssues": {"nodes": nodes}}))
    payload = json.dumps({"tool_name": "Bash", "tool_input": {"command": command}, "cwd": root})
    out = subprocess.run([sys.executable, HOOK], input=payload, capture_output=True, text=True, env=env).stdout
    calls = open(log).read().splitlines() if os.path.exists(log) else []
    if not out.strip():
        return "allow", "", calls
    answer = json.loads(out)["hookSpecificOutput"]
    return answer["permissionDecision"], answer["permissionDecisionReason"], calls


def close_cases(root):
    """Closing a parent over open sub-issues is refused, whoever asks."""
    failures = 0

    def check(name, ok, detail=""):
        nonlocal failures
        failures += not ok
        print(f"{'PASS' if ok else 'FAIL'} close: {name}{' (' + detail + ')' if detail and not ok else ''}")

    got, reason, calls = close_decision("gh issue close 860 -R o/r --reason completed", root, [1986, 3586], [7])
    check("a parent with open sub-issues is refused", got == "deny", got)
    check("the refusal names the open sub-issues and only those",
          "#1986" in reason and "#3586" in reason and "#7" not in reason and "#860" in reason, reason)
    check("the lookup asks about that issue in that repository",
          calls == ["issue view 860 --json subIssues -R o/r"], str(calls))

    got, _, calls = close_decision("gh issue close 860", root, [], [7, 8])
    check("a parent whose sub-issues are all closed may close", got == "allow", got)
    check("with no -R the lookup names no repository", calls == ["issue view 860 --json subIssues"], str(calls))

    got, _, _ = close_decision("gh issue close 12 --repo o/r", root, [])
    check("an issue with no sub-issues may close", got == "allow", got)

    got, _, calls = close_decision(
        "gh issue close https://github.com/o/r/issues/860 --comment 'done'", root, [1986])
    check("an issue given as a URL is looked up as given", got == "deny"
          and calls == ["issue view https://github.com/o/r/issues/860 --json subIssues"], f"{got} {calls}")

    got, _, calls = close_decision("gh issue close --reason completed -c done 860", root, [1986])
    check("a flag's value before the issue is not read as the issue",
          got == "deny" and calls == ["issue view 860 --json subIssues"], f"{got} {calls}")

    got, _, _ = close_decision("gh issue close 860 -R o/r", root, [1986], active_run=True)
    check("an active gh-issues run does not unlock the close", got == "deny", got)

    got, _, _ = close_decision("gh issue close 860 -R o/r", root, [1986], gh_exit=1)
    check("a failed lookup lets the close through", got == "allow", got)

    got, _, calls = close_decision('gh issue close "$n" -R o/r', root, [1986])
    check("a number the hook cannot read is let through without a lookup", got == "allow" and calls == [],
          f"{got} {calls}")

    got, _, calls = close_decision("cat > notes.md <<'EOF'\nrun gh issue close 860 later\nEOF", root, [1986])
    check("a close inside a heredoc is data", got == "allow" and calls == [], f"{got} {calls}")

    got, _, calls = close_decision("gh issue close 860 -R o/r && gh issue close 861 -R o/r", root, [1986])
    check("every close in the command is looked up", got == "deny" and len(calls) == 2, f"{got} {calls}")
    return failures


if __name__ == "__main__":
    sys.exit(main())
