#!/usr/bin/env python3
"""Intercept git commands that would silently discard uncommitted work.

`git checkout -- <path>` is the classic way an agent reverting a one-line
experiment (a mutation check, a scratch edit) takes the WHOLE file back to HEAD
and destroys every unstaged edit made since the last commit. The loss is silent:
git prints nothing and exits 0.

This hook does not guess intent. It asks two questions the command itself
cannot answer:

  1. Is this command in the discard family (checkout/restore/reset --hard/clean -f)?
  2. Does it actually target a path that has uncommitted changes right now?

Only when both are true does it interrupt, and it names the files at risk so the
answer is an informed one. A revert of a clean file, a branch switch, and every
non-git command pass through untouched.

Commands that destroy committed or stashed work instead (force-push, deleting a
remote branch, force-deleting a branch whose commits are on no other ref,
dropping a stash) get `ask`: the user approves or refuses at the prompt.

Exit 0 with no output = allow. Exit 0 with a permissionDecision = surface it.
Any internal error is allowed through: a broken guard must never wedge a shell.
"""

import json
import os
import re
import shlex
import subprocess
import sys

# Subcommands that can overwrite the working tree from another commit or the index.
DISCARD_SUBCOMMANDS = {"checkout", "restore", "reset", "clean", "switch"}

# Splits a shell line into individual commands. Deliberately crude — the goal is
# to find a `git` invocation anywhere in a compound line, not to parse bash.
COMMAND_SEPARATOR = re.compile(r"(?:\|\||&&|[;\n|])")


def parse_git_invocations(command_line):
    """Every `git ...` argv in a (possibly compound) shell line."""
    invocations = []
    for fragment in COMMAND_SEPARATOR.split(command_line):
        try:
            tokens = shlex.split(fragment)
        except ValueError:
            # Unbalanced quotes: not parseable, so not judgeable.
            continue
        if not tokens:
            continue
        # Strip an env-var prefix (`FOO=bar git ...`) and a leading `command`/`sudo`.
        while tokens and ("=" in tokens[0].split(" ")[0] and not tokens[0].startswith("-")
                          and "/" not in tokens[0].split("=")[0]):
            tokens = tokens[1:]
        while tokens and tokens[0] in {"command", "sudo", "nice", "time"}:
            tokens = tokens[1:]
        if not tokens or os.path.basename(tokens[0]) != "git":
            continue
        invocations.append(tokens)
    return invocations


def split_global_flags(tokens):
    """Return (repo_dir, subcommand, rest) from a git argv."""
    index = 1
    repo_dir = None
    while index < len(tokens):
        token = tokens[index]
        if token == "-C" and index + 1 < len(tokens):
            repo_dir = tokens[index + 1]
            index += 2
        elif token in {"-c", "--namespace", "--work-tree", "--git-dir"} and index + 1 < len(tokens):
            index += 2
        elif token.startswith("-"):
            index += 1
        else:
            return repo_dir, token, tokens[index + 1:]
    return repo_dir, None, []


def dirty_paths(repo_dir):
    """Repo-relative paths with staged or unstaged changes, as reported by git."""
    try:
        result = subprocess.run(
            ["git", "status", "--porcelain", "--untracked-files=no"],
            cwd=repo_dir or os.getcwd(),
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return set()
    if result.returncode != 0:
        return set()

    paths = set()
    for line in result.stdout.splitlines():
        if len(line) < 4:
            continue
        path = line[3:]
        # Renames read `old -> new`; the new name is the one on disk.
        if " -> " in path:
            path = path.split(" -> ", 1)[1]
        paths.add(path.strip().strip('"'))
    return paths


def repo_relative(path, repo_dir):
    """A command-line path as git would name it, or None if it escapes the repo."""
    base = os.path.abspath(repo_dir or os.getcwd())
    try:
        top = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            cwd=base,
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if top.returncode != 0:
        return None
    root = top.stdout.strip()
    # git reports the resolved top level; resolve ours too, or a symlinked route
    # (macOS /tmp, /var) never matches it and the discard slips through.
    absolute = os.path.realpath(os.path.join(base, path))
    if not absolute.startswith(root):
        return None
    return os.path.relpath(absolute, root)


def targeted_paths(subcommand, arguments):
    """The pathspecs a discard-family command would overwrite.

    `["."]` means "everything reachable from here" — `git checkout .`,
    `git reset --hard`, `git clean -fd` all have that reach.
    """
    if subcommand == "reset":
        return ["."] if "--hard" in arguments else []

    if subcommand == "clean":
        forced = any(flag == "-f" or flag == "--force"
                     or (flag.startswith("-") and not flag.startswith("--") and "f" in flag)
                     for flag in arguments)
        # Untracked files only unless -x/-X; either way nothing tracked is lost,
        # so this is reported only for the forced form, where scratch work dies.
        return ["."] if forced else []

    if subcommand == "switch":
        return ["."] if {"--discard-changes", "-f", "--force"} & set(arguments) else []

    # A forced branch switch overwrites every local edit, and the branch name is not a path.
    if subcommand == "checkout" and {"-f", "--force"} & set(arguments):
        return ["."]

    # `git restore --staged <path>` (without `--worktree`) rewrites the INDEX only
    # and leaves the file on disk byte-identical, so it can lose nothing. Flagging
    # it would train the reader to click through the prompt that matters.
    if subcommand == "restore":
        staged = any(flag in {"--staged", "-S"} for flag in arguments)
        worktree = any(flag in {"--worktree", "-W"} for flag in arguments)
        if staged and not worktree:
            return []

    # checkout / restore: paths are whatever follows `--`, else the non-flag
    # arguments that name something on disk (a bare branch name does not).
    if "--" in arguments:
        return arguments[arguments.index("--") + 1:]

    candidates = []
    skip_next = False
    for argument in arguments:
        if skip_next:
            skip_next = False
            continue
        if argument in {"--source", "-s", "--worktree", "-W", "--staged", "-S"}:
            skip_next = argument in {"--source", "-s"}
            continue
        if argument.startswith("-"):
            continue
        candidates.append(argument)

    if subcommand == "restore":
        return candidates
    # `git checkout <branch>` is not a discard; only treat an argument as a
    # pathspec when it actually exists in the working tree.
    return [candidate for candidate in candidates if os.path.exists(candidate)]


def endangered(command_line):
    """Repo-relative dirty paths this command line would overwrite."""
    at_risk = []
    for tokens in parse_git_invocations(command_line):
        repo_dir, subcommand, arguments = split_global_flags(tokens)
        if subcommand not in DISCARD_SUBCOMMANDS:
            continue
        targets = targeted_paths(subcommand, arguments)
        if not targets:
            continue
        dirty = dirty_paths(repo_dir)
        if not dirty:
            continue
        for target in targets:
            relative = repo_relative(target, repo_dir)
            if relative is None:
                continue
            if relative in {".", ""}:
                at_risk.extend(sorted(dirty))
                continue
            prefix = relative.rstrip("/") + "/"
            at_risk.extend(sorted(p for p in dirty if p == relative or p.startswith(prefix)))
    # Order-preserving dedup, so the message reads as a list rather than a set.
    seen = set()
    return [p for p in at_risk if not (p in seen or seen.add(p))]


def short_flags(arguments):
    """Single-letter flags, with bundles like `-uf` split apart."""
    letters = set()
    for argument in arguments:
        if argument.startswith("-") and not argument.startswith("--") and len(argument) > 1:
            letters.update(argument[1:])
    return letters


def git_output(repo_dir, *args):
    """stdout of a read-only git query, or None when it fails."""
    try:
        result = subprocess.run(["git", *args], cwd=repo_dir or os.getcwd(),
                                capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    return result.stdout if result.returncode == 0 else None


def push_risk(arguments):
    letters = short_flags(arguments)
    forced = "f" in letters or any(
        argument == "--force" or argument.startswith("--force-with-lease") for argument in arguments)
    deleting = "d" in letters or "--delete" in arguments
    refspecs = [argument for argument in arguments if not argument.startswith("-")][1:]
    if forced or any(refspec.startswith("+") for refspec in refspecs):
        return "force-push rewrites remote history; commits others fetched can be lost"
    if deleting or any(refspec.startswith(":") for refspec in refspecs):
        return "this push deletes a remote branch"
    return None


def branch_risk(repo_dir, arguments):
    letters = short_flags(arguments)
    if "r" in letters or "--remotes" in arguments:
        return None
    deleting = bool({"d", "D"} & letters) or "--delete" in arguments
    forced = bool({"f", "D"} & letters) or "--force" in arguments
    if not (deleting and forced):
        return None
    lost = []
    for branch in (argument for argument in arguments if not argument.startswith("-")):
        # Commits on this branch that no other branch, remote-tracking ref or tag holds.
        count = git_output(repo_dir, "rev-list", "--count", f"refs/heads/{branch}", "--not",
                           f"--exclude={branch}", "--branches", "--remotes", "--tags")
        if count and int(count.strip()) > 0:
            lost.append(f"{branch} ({count.strip()} commit(s) on no other ref)")
    if lost:
        return "force-deleting branches with unmerged commits: " + ", ".join(lost)
    return None


def stash_risk(repo_dir, arguments):
    if not arguments or arguments[0] not in {"drop", "clear"}:
        return None
    if not (git_output(repo_dir, "stash", "list") or "").strip():
        return None
    return f"`git stash {arguments[0]}` permanently drops stashed work"


def history_risks(command_line):
    """Reasons this line would destroy committed or stashed work, for the user to approve."""
    reasons = []
    for tokens in parse_git_invocations(command_line):
        repo_dir, subcommand, arguments = split_global_flags(tokens)
        if subcommand == "push":
            reason = push_risk(arguments)
        elif subcommand == "branch":
            reason = branch_risk(repo_dir, arguments)
        elif subcommand == "stash":
            reason = stash_risk(repo_dir, arguments)
        else:
            reason = None
        if reason:
            reasons.append(reason)
    return reasons


def main():
    try:
        payload = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        return
    command_line = (payload.get("tool_input") or {}).get("command")
    if not isinstance(command_line, str) or "git" not in command_line:
        return

    at_risk = endangered(command_line)
    if not at_risk:
        reasons = history_risks(command_line)
        if reasons:
            # `ask` rather than `deny`: no safer command does the same job, so the
            # only question is whether the user wants it, and a prompt asks exactly that.
            print(json.dumps({
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "ask",
                    "permissionDecisionReason": (
                        "Destructive git command: " + "; ".join(reasons)
                        + ". Approve only if you asked for this."
                    ),
                }
            }))
        return

    listed = "\n".join(f"  - {path}" for path in at_risk[:20])
    if len(at_risk) > 20:
        listed += f"\n  … and {len(at_risk) - 20} more"

    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": (
                "Blocked: this would discard uncommitted changes in files that are "
                f"currently modified:\n{listed}\n\n"
                "It takes the WHOLE file back to HEAD — every unstaged edit goes with "
                "whatever you meant to undo, silently and with exit code 0. Do not "
                "retry this command. Use one of these instead:\n"
                "  - reverse the exact edit with the same tool that made it "
                "(the reliable way to undo a mutation check)\n"
                "  - restore from a copy taken before the edit "
                "(cp <file> /tmp/x.bak first, next time)\n"
                "  - if the file is genuinely disposable, write the committed "
                "content back explicitly: git show HEAD:<path> > <path>\n"
                "If the user explicitly asked for this exact revert, say so and let "
                "them run it themselves."
            ),
        }
    }))


if __name__ == "__main__":
    try:
        main()
    except Exception:  # noqa: BLE001 - a guard that crashes must not block the shell
        pass
