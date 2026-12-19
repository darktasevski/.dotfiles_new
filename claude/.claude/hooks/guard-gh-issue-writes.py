#!/usr/bin/env python3
"""Route GitHub issue writes through the gh-issues skill.

Filing an issue by hand with `gh issue create`, or linking one with
`gh api .../sub_issues`, skips what the gh-issues skill exists to guarantee:
native parent and blocker links, labels that satisfy the repository's taxonomy,
a milestone on every issue, the standard title and body, a batch preview as the
approval point, and a verify pass. Measured 2026-09-27: six hand-filed issues
all lacked a milestone and a priority, and one blocker relation existed only as
body prose. The skill was listed for the last of them and still skipped.

This hook does not judge the content. It asks one question: is this Bash
command an issue write (create, edit, comment, a label or milestone write, or a
`gh api` write to issues, labels, milestones, sub-issues, or a GraphQL
mutation), and is a gh-issues run NOT in progress? The skill records every
approved write in `<run-dir>/ledger.md` before making it, so a ledger touched
within the last hour under `$TMPDIR/gh-issues-run.*` means the skill is driving,
and its writes pass. A command that reads its title, body, or labels from a
`gh-issues-run.*` file also passes.

Reads never block: `gh issue view/list`, `gh label list`, `gh api -X GET`, a
`gh api` call with no fields, and a GraphQL `query`.

A second question, asked of every `gh issue close`: does that issue still have
an open sub-issue? If so the close is refused, whoever asks and whether or not a
gh-issues run is active, because gh-issues never closes anything. A closed parent
hides its open children from every view that reads the parent. The hook asks
GitHub itself, so an issue number it cannot read from the command (a shell
variable) or a lookup that fails lets the close through.

Exit 0 with no output = allow. Exit 0 with a permissionDecision = surface it.
Any internal error is allowed through: a broken guard must never wedge a shell.
"""

import glob
import json
import os
import re
import shlex
import subprocess
import sys
import time

ACTIVE_RUN_SECONDS = 60 * 60
LOOKUP_SECONDS = 10

ISSUE_CLOSE = re.compile(r"\bgh\s+issue\s+close\b")
ISSUE_REFERENCE = re.compile(r"^(?:\d+|https://\S+/issues/\d+)$")
# Flags of `gh issue close` that take a value, so the value is not read as the issue.
CLOSE_VALUE_FLAGS = {"-c", "--comment", "-r", "--reason", "--duplicate-of"}

ISSUE_WRITE = re.compile(r"\bgh\s+issue\s+(create|edit|comment)\b")
LABEL_WRITE = re.compile(r"\bgh\s+label\s+(create|edit)\b")
API_CALL = re.compile(r"\bgh\s+api\b")
# `\S*` rather than two path components: the owner/repo is often a shell variable
# (`repos/$R/issues/…`) or gh's `{owner}/{repo}` placeholder.
API_TARGET = re.compile(r"\brepos/\S*/(issues|labels|milestones)\b")
WRITE_METHOD = re.compile(r"(?:-X|--method)[\s=]*['\"]?(POST|PATCH|PUT|DELETE)\b", re.IGNORECASE)
READ_METHOD = re.compile(r"(?:-X|--method)[\s=]*['\"]?GET\b", re.IGNORECASE)
FIELD_FLAG = re.compile(r"(?:^|\s)(?:-f|-F|--field|--raw-field|--input)(?:[\s=]|$)")
# Where one shell command ends and the next begins. Deliberately crude: the aim
# is to scope a `gh api` call's flags to that call, not to parse bash.
SEGMENT_END = re.compile(r"(?:\|\||&&|[;\n|])")
HEREDOC = re.compile(r"<<-?\s*(['\"]?)(\w+)\1[^\n]*\n.*?\n\s*\2\s*(?:\n|$)", re.DOTALL)


def strip_heredocs(command_line):
    """Drop heredoc bodies: text written to a file is data, not a command."""
    return HEREDOC.sub("\n", command_line)


def api_segments(command_line):
    """The text of each `gh api` call, up to the end of its shell command."""
    segments = []
    for match in API_CALL.finditer(command_line):
        rest = command_line[match.start():]
        end = SEGMENT_END.search(rest, len("gh api"))
        segments.append(rest[: end.start()] if end else rest)
    return segments


def is_api_write(segment):
    if "graphql" in segment:
        return re.search(r"\bmutation\b", segment) is not None
    if not API_TARGET.search(segment):
        return False
    if READ_METHOD.search(segment):
        return False
    # gh api defaults to POST when any field or --input is given.
    return bool(WRITE_METHOD.search(segment) or FIELD_FLAG.search(segment))


def issue_writes(command_line):
    text = strip_heredocs(command_line)
    found = [m.group(0) for m in ISSUE_WRITE.finditer(text)]
    found += [m.group(0) for m in LABEL_WRITE.finditer(text)]
    found += ["gh api (write)" for segment in api_segments(text) if is_api_write(segment)]
    return found


def close_targets(command_line):
    """(issue, repository or None) for each `gh issue close` whose issue is readable."""
    text = strip_heredocs(command_line)
    targets = []
    for match in ISSUE_CLOSE.finditer(text):
        rest = text[match.end():]
        end = SEGMENT_END.search(rest)
        try:
            words = shlex.split(rest[: end.start()] if end else rest)
        except ValueError:
            continue
        issue = repository = None
        skip = False
        for index, word in enumerate(words):
            if skip:
                skip = False
            elif word in ("-R", "--repo"):
                repository = words[index + 1] if index + 1 < len(words) else None
                skip = True
            elif word.startswith("--repo="):
                repository = word.split("=", 1)[1]
            elif word in CLOSE_VALUE_FLAGS:
                skip = True
            elif not word.startswith("-") and issue is None:
                issue = word
        if issue and ISSUE_REFERENCE.match(issue):
            targets.append((issue, repository))
    return targets


def open_sub_issues(issue, repository, cwd):
    """Numbers of the issue's open sub-issues; None when GitHub cannot be asked."""
    command = ["gh", "issue", "view", issue, "--json", "subIssues"]
    if repository:
        command += ["-R", repository]
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=LOOKUP_SECONDS,
                                cwd=cwd if cwd and os.path.isdir(cwd) else None)
        if result.returncode != 0:
            return None
        nodes = json.loads(result.stdout)["subIssues"]["nodes"]
        return [node["number"] for node in nodes if node.get("state") == "OPEN"]
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
        return None


def deny(reason):
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
    }))


def skill_run_active(now=None):
    now = time.time() if now is None else now
    root = os.environ.get("TMPDIR") or "/tmp"
    for ledger in glob.glob(os.path.join(root, "gh-issues-run.*", "ledger.md")):
        try:
            if now - os.path.getmtime(ledger) <= ACTIVE_RUN_SECONDS:
                return True
        except OSError:
            continue
    return False


def main():
    try:
        payload = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        return
    command_line = (payload.get("tool_input") or {}).get("command")
    if not isinstance(command_line, str) or "gh " not in command_line:
        return

    blocked = []
    for issue, repository in close_targets(command_line):
        still_open = open_sub_issues(issue, repository, payload.get("cwd"))
        if still_open:
            number = issue.rsplit("/", 1)[-1]
            blocked.append(f"#{number} has open sub-issues: " + ", ".join(f"#{n}" for n in still_open))
    if blocked:
        deny(
            "Blocked: closing a parent issue over open sub-issues ("
            + "; ".join(blocked) + ").\n\n"
            "A closed parent hides its open sub-issues from every view that reads the "
            "parent. Close or re-parent them first, or run the safe-to-close skill on "
            "the parent to see what is left. Do not retry this command.\n"
            "If the user explicitly asked for this exact close, say so and let them "
            "run it themselves."
        )
        return

    writes = issue_writes(command_line)
    if not writes:
        return
    if "gh-issues-run." in command_line or skill_run_active():
        return

    listed = ", ".join(sorted(set(writes)))
    deny(
        f"Blocked: GitHub issue write outside the gh-issues skill ({listed}).\n\n"
        "Filing, linking, labelling, milestoning, and commenting on issues go "
        "through the gh-issues skill (file, link, or audit mode). It sets native "
        "parent and blocker links, taxonomy labels, and a milestone, previews the "
        "batch for approval, and verifies the result. Invoke the gh-issues skill "
        "and let it make this write. Do not retry this command.\n"
        "If the user explicitly asked for this exact raw gh command, say so and "
        "let them run it themselves."
    )


if __name__ == "__main__":
    try:
        main()
    except Exception:  # noqa: BLE001 - a guard that crashes must not block the shell
        pass
