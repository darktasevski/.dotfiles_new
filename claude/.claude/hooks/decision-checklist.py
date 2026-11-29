#!/usr/bin/env python3
"""Run the /ideal checklist at the moment an agent hands the user a decision.

"Lead with the ideal, check every premise" is a standing rule that fails because
nothing triggers it when the options are actually being written. This hook fires
on the calls that present a decision (AskUserQuestion, a wrap_up carrying an
ask/buttons) and on the calls that brief another session (start_session,
hand_off_to_session), where an inherited option set becomes the child's whole
search space.

Two modes, chosen by `--mode` in settings.json:

  inject  attach the checklist as additionalContext. Claude Code delivers that
          next to the tool RESULT, so it reaches the model only after the user
          has seen the options: it shapes the follow-up prose, not the call.
  deny    hold the first such call of each user turn with the checklist as the
          reason, then let the retry through. The only mode in which the
          checklist is read before the options are shown.

A call carrying the marker HOOK-PROBE is always denied with a diagnostic, so the
hook can be shown firing on a tool without the call reaching the user.

Any internal error allows the call: a broken guard must never wedge a session.
"""

import argparse
import hashlib
import json
import os
import sys
import tempfile

PROBE_MARKER = "HOOK-PROBE"

BRIEF_TOOLS = {"mcp__ccd_session__start_session", "mcp__ccd_session__hand_off_to_session"}

DECISION_CHECKLIST = """\
Decision checklist (the /ideal procedure, run at the point of decision):
(a) Premises: every fact an option rests on was read in this session and is cited \
(path + symbol, doc section, command output), or is marked "open: <why it cannot be \
checked here>". Do not characterize a file, doc, or plan you have not read this session. \
That includes the premise under the advantage that puts your recommendation ahead: \
trace what must happen for it to pay off, and check each link the code can answer. \
It also includes what each option changes: read every component it edits, removes, or \
merges for what triggers it, who consumes it, its timing, and why it is separate. \
For an option that changes code, config, schema, or a documented contract, it includes \
the target repository's enforcement: the blocking gates and accepted ADRs that its own \
gate catalog, ADR index, or hook config ties to what the option touches, read as they \
stand on the integration branch, as evidence and never run. An option a gate forbids \
outright is dropped and named in the question with that gate; one that breaks an \
accepted ADR is put as a proposal to amend it, never as an ordinary choice; if none \
survives, ask about the conflict itself. Details: ideal step 2.
(b) Ideal: derive the uncompromised end state ("if time and labor were no object") from \
the problem; if no option is it, add it, first. Calling an option the ideal or the \
recommendation is a claim that needs (a) like any other.
(c) Framing: did the options come from the problem, or from a brief's, plan's, or the \
question's own framing? An option set you were handed is a hypothesis, not the space.
(d) Compromises: name each other option as a compromise against the ideal: what it \
gives up, and whether that is a hard constraint or a choice the user can decline.
Full procedure: ~/.claude/skills/ideal/SKILL.md"""

BRIEF_CHECKLIST = """\
Brief checklist (the receiving session inherits this framing as its search space):
- State each open decision as the problem plus its constraints, each constraint with \
where it was verified. Never as a pre-made option set ("A versus B").
- A recommendation of yours may follow, labelled as yours, with the premises it rests \
on, checked or open.
- Facts you did not verify this session go in as open, not as givens."""

HOLD_NOTE = (
    "\n\nThis call was held once so the checklist runs before it takes effect. "
    "Revise the call if the checklist changes it, then make it again; the retry passes."
)


def decision_kind(tool_name, tool_input):
    """'decision', 'brief', or None when the call presents nothing to decide."""
    if tool_name == "AskUserQuestion":
        return "decision"
    if tool_name == "mcp__ccd_turn__wrap_up":
        # A recap-only wrap_up hands the user nothing to choose.
        return "decision" if tool_input.get("ask") or tool_input.get("actions") else None
    if tool_name in BRIEF_TOOLS:
        # An "offer" carries only a title, and a proposal_id start replays a brief
        # already checked; neither has framing to inherit.
        brief = "".join(str(tool_input.get(key) or "")
                        for key in ("prompt", "background", "remaining_plan"))
        return "brief" if brief.strip() else None
    return None


def current_turn_id(transcript_path):
    """An id for the current user turn, or None if it cannot be found.

    Current transcripts stamp every user entry, tool results included, with the
    `promptId` of the turn it belongs to. Older ones lack it; there, the turn is the
    latest `type: user` entry that is neither meta nor a tool_result.
    """
    if not transcript_path or not os.path.isfile(transcript_path):
        return None
    with open(transcript_path, "rb") as handle:
        handle.seek(0, os.SEEK_END)
        size = handle.tell()
        # A turn's tool traffic can be long; read a generous tail, not the file.
        handle.seek(max(0, size - 4 * 1024 * 1024))
        lines = handle.read().decode("utf-8", errors="replace").splitlines()
    for line in reversed(lines):
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if entry.get("type") != "user":
            continue
        if entry.get("promptId"):
            return entry["promptId"]
        if entry.get("isMeta"):
            continue
        content = (entry.get("message") or {}).get("content")
        if isinstance(content, list) and any(
                isinstance(part, dict) and part.get("type") == "tool_result" for part in content):
            continue
        return entry.get("uuid")
    return None


def already_held(session_id, turn_id, kind):
    """Record a hold for this turn and kind; True if one was already recorded."""
    state_dir = os.path.join(tempfile.gettempdir(), "claude-decision-checklist")
    os.makedirs(state_dir, exist_ok=True)
    key = hashlib.sha256(f"{session_id}\0{turn_id}\0{kind}".encode()).hexdigest()
    marker = os.path.join(state_dir, key)
    try:
        with open(marker, "x"):
            return False
    except FileExistsError:
        return True


def respond(**fields):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", **fields}}))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("inject", "deny"), default="inject")
    mode = parser.parse_args().mode

    payload = json.load(sys.stdin)
    tool_name = payload.get("tool_name") or ""
    tool_input = payload.get("tool_input") or {}

    if PROBE_MARKER in json.dumps(tool_input):
        respond(permissionDecision="deny", permissionDecisionReason=(
            f"{PROBE_MARKER}: decision-checklist hook fired for {tool_name} "
            f"(mode={mode}, kind={decision_kind(tool_name, tool_input)}, "
            f"turn={current_turn_id(payload.get('transcript_path'))})"))
        return

    kind = decision_kind(tool_name, tool_input)
    if kind is None:
        return
    checklist = DECISION_CHECKLIST if kind == "decision" else BRIEF_CHECKLIST

    if mode == "deny":
        turn_id = current_turn_id(payload.get("transcript_path"))
        # Without a turn boundary a hold could never be released; fall back to inject.
        if turn_id is not None:
            if not already_held(payload.get("session_id"), turn_id, kind):
                respond(permissionDecision="deny", permissionDecisionReason=checklist + HOLD_NOTE)
            return

    respond(additionalContext=checklist)


if __name__ == "__main__":
    try:
        main()
    except Exception:  # noqa: BLE001 - a guard that crashes must not block the session
        pass
