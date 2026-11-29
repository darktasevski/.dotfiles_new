#!/usr/bin/env python3
"""Deny three shell habits that have each cost real work more than once.

1. A `git commit` run in the foreground. The Bash tool kills a foreground call
   at its timeout; pre-commit gates run for minutes and signing happens last,
   so the kill strands staged edits in pre-commit's patch stash and can leave a
   signing prompt unanswered. A commit runs with `run_in_background` and is
   confirmed with `git log`. A shell `timeout ... git commit` is the same kill.
2. Stopping a build or test run by process name (`pkill -f`, `killall`,
   `pgrep ... | kill`). Parallel sessions in other worktrees run the same
   commands, and a name match kills theirs too.
3. A verification run piped into `tail` / `head` / `grep` without `pipefail`.
   A pipeline reports its last command's status, so a failed suite exits 0 and
   is announced as passing.

Exit 0 with no output = allow. Exit 0 with a permissionDecision = surface it.
Any internal error is allowed through: a broken guard must never wedge a shell.
"""

import json
import os
import re
import shlex
import sys

HEREDOC = re.compile(r"<<-?\s*(['\"]?)(\w+)\1[^\n]*\n.*?\n\s*\2\s*(?:\n|$)", re.DOTALL)
COMMAND_PREFIXES = {"command", "sudo", "nice", "time", "env", "exec", "nohup"}

BUILD_OR_TEST_PROCESS = re.compile(
    r"xcodebuild|xctest|XCTRunner|test-ios|test-catalyst|test-rust|check-pre-pr|"
    r"simctl|swift-frontend|swift-build|swift-test|cargo|rustc|mutation-probe",
    re.IGNORECASE,
)
VERIFICATION_RUN = re.compile(
    r"(?:^|/)(?:test[-_][\w-]*|check[-_][\w-]*|lint|smoke|mutation-probe)\.(?:sh|py)\b|"
    r"\bxcodebuild\b.*\b(?:test|build-for-testing|test-without-building)\b|"
    r"\b(?:cargo|swift)\s+(?:test|nextest|clippy)\b|"
    r"\b(?:pytest|ctest|go\s+test|npm\s+(?:run\s+)?test|pnpm\s+(?:run\s+)?test)\b"
)
TRIMMING_STAGE = {"tail", "head", "grep", "egrep", "rg", "sed", "awk", "cut"}


def strip_heredocs(command_line):
    """Drop heredoc bodies: text written to a file is data, not a command."""
    return HEREDOC.sub("\n", command_line)


def strip_prefixes(tokens):
    """Drop env assignments and wrapper commands so argv[0] is the real program."""
    while tokens and (re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", tokens[0]) or tokens[0] in COMMAND_PREFIXES):
        tokens = tokens[1:]
    return tokens


def pipelines(command_line):
    """Each and-or list split into its pipeline stages, as argvs.

    Tokenized with shlex so a `|` inside quotes (`grep -E 'FAIL|PASS'`) stays data.
    `$(...)` and backticks hold their own commands and are scanned as their own lists.
    """
    text = strip_heredocs(command_line).replace("\n", ";").replace("`", ";")
    lexer = shlex.shlex(text, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    try:
        tokens = list(lexer)
    except ValueError:
        return []
    found, stages, current = [], [], []

    def close_stage():
        nonlocal current
        stage = strip_prefixes(current)
        if stage:
            stages.append(stage)
        current = []

    for token in tokens:
        if token in {"|", "|&"}:
            close_stage()
        elif set(token) <= set(";&|()") and token not in {"&>", ">&"}:
            close_stage()
            if stages:
                found.append(stages)
            stages = []
        else:
            current.append(token)
    close_stage()
    if stages:
        found.append(stages)
    return found


def git_subcommand(tokens):
    if not tokens or os.path.basename(tokens[0]) != "git":
        return None
    index = 1
    while index < len(tokens):
        token = tokens[index]
        if token in {"-C", "-c", "--namespace", "--work-tree", "--git-dir"}:
            index += 2
        elif token.startswith("-"):
            index += 1
        else:
            return token
    return None


def shell_timeout_wraps_commit(tokens):
    """`timeout 600 git commit ...` / `gtimeout ...`."""
    if not tokens or os.path.basename(tokens[0]) not in {"timeout", "gtimeout"}:
        return False
    rest = tokens[1:]
    while rest and (rest[0].startswith("-") or re.match(r"^\d+[smhd]?$", rest[0])):
        rest = rest[1:]
    return git_subcommand(strip_prefixes(rest)) == "commit"


def foreground_commit(stages_list, background):
    for stages in stages_list:
        for tokens in stages:
            if shell_timeout_wraps_commit(tokens):
                return (
                    "Blocked: a shell timeout wraps `git commit`. Never put a timeout on a "
                    "commit: gates run for minutes and signing happens last, so a kill strands "
                    "the staged edits. Drop the `timeout` and run the commit with "
                    "run_in_background, then confirm it with `git log -1`."
                )
            if git_subcommand(tokens) == "commit" and not background:
                return (
                    "Blocked: `git commit` in the foreground. The Bash tool kills a foreground "
                    "call at its timeout, and a kill mid-gate strands staged edits in "
                    "pre-commit's stash and can leave signing unanswered. Re-issue the same "
                    "command with run_in_background: true, wait for its notification, and "
                    "confirm with `git log -1`. Make no edits while it runs."
                )
    return None


def name_matched_kill(stages_list):
    for stages in stages_list:
        names = [os.path.basename(tokens[0]) for tokens in stages]
        for tokens in stages:
            program = os.path.basename(tokens[0])
            pattern = " ".join(tokens[1:])
            killing_by_name = program in {"pkill", "killall"} or (
                program == "pgrep" and any(name in {"kill", "xargs"} for name in names)
            )
            if killing_by_name and BUILD_OR_TEST_PROCESS.search(pattern):
                return (
                    f"Blocked: `{program}` matches build/test processes by name. Parallel "
                    "sessions in other worktrees run the same commands, so a name match kills "
                    "their runs too. Stop only the run you started: by the PID or process group "
                    "you captured when launching it (or the background task's own stop), never "
                    "by name."
                )
    return None


def substituted_pgrep_kill(command_line):
    """`kill $(pgrep -f xcodebuild)`: the substitution splits pgrep into its own list."""
    text = strip_heredocs(command_line)
    for match in re.finditer(r"\bkill\b[^;&|\n]*(?:\$\(|`)\s*pgrep\b([^)`]*)", text):
        if BUILD_OR_TEST_PROCESS.search(match.group(1)):
            return (
                "Blocked: `kill $(pgrep ...)` matches build/test processes by name. Parallel "
                "sessions in other worktrees run the same commands, so a name match kills "
                "their runs too. Stop only the run you started, by its captured PID or "
                "process group."
            )
    return None


def masked_verification(stages_list, command_line):
    if re.search(r"\bpipefail\b|PIPESTATUS|pipestatus", command_line):
        return None
    for stages in stages_list:
        if len(stages) < 2:
            continue
        for index, tokens in enumerate(stages[:-1]):
            if not VERIFICATION_RUN.search(" ".join(tokens)):
                continue
            later = {os.path.basename(stage[0]) for stage in stages[index + 1:]}
            trimming = sorted(later & TRIMMING_STAGE)
            if trimming:
                return (
                    f"Blocked: a verification run is piped into `{trimming[0]}`. A pipeline "
                    "reports its LAST command's exit status, so a failing run reads as green. "
                    "Redirect to a log and record the real status in it, then read the log:\n"
                    "  cmd > /tmp/run.log 2>&1; echo \"EXIT=$?\" >> /tmp/run.log\n"
                    "If a pipe is truly needed, add `set -o pipefail` first."
                )
    return None


def main():
    try:
        payload = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        return
    tool_input = payload.get("tool_input") or {}
    command_line = tool_input.get("command")
    if not isinstance(command_line, str):
        return
    background = bool(tool_input.get("run_in_background"))

    stages_list = pipelines(command_line)
    reason = (
        foreground_commit(stages_list, background)
        or name_matched_kill(stages_list)
        or substituted_pgrep_kill(command_line)
        or masked_verification(stages_list, command_line)
    )
    if not reason:
        return
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
    }))


if __name__ == "__main__":
    try:
        main()
    except Exception:  # noqa: BLE001 - a guard that crashes must not block the shell
        pass
