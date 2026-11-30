#!/usr/bin/env python3
"""Behaviour tests for guard-git-discard.py, driven through its stdin/stdout contract.

Every case runs the hook as a subprocess inside a throwaway repository with a bare
remote, so nothing on this machine's real repositories is touched.
Run: python3 ~/.claude/hooks/tests/test_guard_git_discard.py
"""

import json
import os
import subprocess
import sys
import tempfile

HOOK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "guard-git-discard.py")


def git(repo, *args):
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)


def make_repo(root, *, dirty=False, unmerged_branch=False, merged_branch=False, stash=False):
    remote = os.path.join(root, "remote.git")
    repo = os.path.join(root, "repo")
    subprocess.run(["git", "init", "-q", "--bare", remote], check=True)
    subprocess.run(["git", "init", "-q", "-b", "main", repo], check=True)
    git(repo, "config", "user.email", "test@example.com")
    git(repo, "config", "user.name", "Test")
    git(repo, "config", "commit.gpgsign", "false")
    git(repo, "remote", "add", "origin", remote)
    with open(os.path.join(repo, "a.txt"), "w") as handle:
        handle.write("one\n")
    git(repo, "add", "a.txt")
    git(repo, "commit", "-q", "-m", "init")
    git(repo, "push", "-q", "-u", "origin", "main")
    if merged_branch:
        git(repo, "branch", "merged")
    if unmerged_branch:
        git(repo, "checkout", "-q", "-b", "feature")
        with open(os.path.join(repo, "b.txt"), "w") as handle:
            handle.write("work\n")
        git(repo, "add", "b.txt")
        git(repo, "commit", "-q", "-m", "work")
        git(repo, "checkout", "-q", "main")
    if stash:
        with open(os.path.join(repo, "a.txt"), "w") as handle:
            handle.write("stashed\n")
        git(repo, "stash", "-q")
    if dirty:
        with open(os.path.join(repo, "a.txt"), "w") as handle:
            handle.write("edited\n")
    return repo


SKILL_FIELDS = {"hook_event_name": "PreSkillShellCommand", "command_name": "test-skill",
                "command_source": "userSettings", "invoked_by": "user"}


def decision(command, repo, event="PreToolUse"):
    payload = {"tool_name": "Bash", "tool_input": {"command": command}}
    if event == "PreSkillShellCommand":
        payload.update(SKILL_FIELDS)
    payload = json.dumps(payload)
    out = subprocess.run([sys.executable, HOOK], input=payload, capture_output=True,
                         text=True, cwd=repo).stdout
    if not out.strip():
        return "allow"
    return json.loads(out)["hookSpecificOutput"]["permissionDecision"]


# (label, repo fixture, command, expected decision)
CASES = [
    # Discarding uncommitted edits: deny, a safer command always exists.
    ("reset --hard on dirty tree", {"dirty": True}, "git reset --hard", "deny"),
    ("checkout -- file on dirty tree", {"dirty": True}, "git checkout -- a.txt", "deny"),
    ("checkout . on dirty tree", {"dirty": True}, "git checkout .", "deny"),
    ("restore file on dirty tree", {"dirty": True}, "git restore a.txt", "deny"),
    ("switch --discard-changes on dirty tree", {"dirty": True}, "git switch --discard-changes main", "deny"),
    ("checkout -f branch on dirty tree", {"dirty": True}, "git checkout -f main", "deny"),
    ("checkout --force branch on dirty tree", {"dirty": True}, "git checkout --force main", "deny"),
    ("switch -f branch on dirty tree", {"dirty": True}, "git switch -f main", "deny"),
    ("reset --hard inside a compound line", {"dirty": True}, "git status && git reset --hard HEAD", "deny"),
    ("restore --staged leaves the file alone", {"dirty": True}, "git restore --staged a.txt", "allow"),
    ("branch switch keeps edits", {"dirty": True}, "git checkout main", "allow"),
    ("reset --soft keeps edits", {"dirty": True}, "git reset --soft HEAD", "allow"),
    ("-C through a symlinked path", {"dirty": True}, "git -C {link} checkout -f main", "deny"),
    ("reset --hard on clean tree", {}, "git reset --hard", "allow"),
    ("checkout -f on clean tree", {}, "git checkout -f main", "allow"),

    # Rewriting or deleting remote history: ask, only the user can want it.
    ("push --force", {}, "git push --force", "ask"),
    ("push -f", {}, "git push -f origin main", "ask"),
    ("push combined short flags", {}, "git push -uf origin main", "ask"),
    ("push --force-with-lease", {}, "git push --force-with-lease origin main", "ask"),
    ("push --force-with-lease=ref", {}, "git push --force-with-lease=main origin main", "ask"),
    ("push +refspec", {}, "git push origin +main", "ask"),
    ("push :refspec deletes", {}, "git push origin :feature", "ask"),
    ("push --delete", {}, "git push --delete origin feature", "ask"),
    ("push -d", {}, "git push origin -d feature", "ask"),
    ("push with -C", {}, "git -C . push --force", "ask"),
    ("plain push", {}, "git push origin main", "allow"),
    ("push -u", {}, "git push -u origin main", "allow"),
    ("push refspec with colon", {}, "git push origin main:main", "allow"),

    # Deleting a branch whose commits live nowhere else: ask.
    ("branch -D unmerged", {"unmerged_branch": True}, "git branch -D feature", "ask"),
    ("branch --delete --force unmerged", {"unmerged_branch": True}, "git branch --delete --force feature", "ask"),
    ("branch -d -f unmerged", {"unmerged_branch": True}, "git branch -d -f feature", "ask"),
    ("branch -D merged", {"merged_branch": True}, "git branch -D merged", "allow"),
    ("branch -d is git's own safe delete", {"unmerged_branch": True}, "git branch -d feature", "allow"),
    ("branch -rD drops a remote-tracking ref only", {"unmerged_branch": True}, "git branch -rD origin/main", "allow"),
    ("branch -D missing branch", {}, "git branch -D nope", "allow"),

    # Dropping stashed work: ask when there is a stash to lose.
    ("stash drop with a stash", {"stash": True}, "git stash drop", "ask"),
    ("stash clear with a stash", {"stash": True}, "git stash clear", "ask"),
    ("stash drop with no stash", {}, "git stash drop", "allow"),
    ("stash pop keeps the entry on conflict", {"stash": True}, "git stash pop", "allow"),
    ("stash list", {"stash": True}, "git stash list", "allow"),

    # A discard outranks an ask in the same line.
    ("deny wins over ask", {"dirty": True}, "git push --force; git reset --hard", "deny"),
    ("non-git command", {"dirty": True}, "ls -la", "allow"),
]


def main():
    failures = 0
    # A skill's inline shell (PreSkillShellCommand) must get the same answer as a Bash call.
    for event in ("PreToolUse", "PreSkillShellCommand"):
        for label, fixture, command, want in CASES:
            with tempfile.TemporaryDirectory() as root:
                repo = make_repo(root, **fixture)
                # A symlinked route to the repo, as macOS gives for /tmp and /var.
                link = os.path.join(root, "link")
                os.symlink(repo, link)
                command = command.format(link=link)
                got = decision(command, repo, event)
            status = "ok  " if got == want else "FAIL"
            failures += got != want
            print(f"{status} {event} {label}: `{command}` got {got}, want {want}")
    print(f"\n{failures} failure(s)")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
