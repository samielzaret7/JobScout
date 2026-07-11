#!/usr/bin/env python3
"""
PreToolUse hook (Claude Code + Codex): hard-deny agent writes to user-owned
surfaces — jobscout.db, dashboard/ code, and the generated views/.

The instruction files already say "never edit these"; this makes it a guarantee.
Reads the tool call as JSON on stdin (both harnesses use the same shape closely
enough: tool_name + tool_input). Emits the shared deny JSON on a hit; exits
silently otherwise.

The project's own scripts legitimately write these paths, so Bash/shell
commands that invoke an allowlisted script pass through.
"""
import json
import re
import sys

PROTECTED = re.compile(r"jobscout\.db|(?:^|[\\/\s\"'`])(?:dashboard|views)[\\/]", re.I)

# commands allowed to touch protected paths (the sanctioned tooling)
ALLOWED_MARKERS = (
    "scripts/writeback.py", "scripts\\writeback.py",
    "scripts/refresh.py", "scripts\\refresh.py",
    "scripts/validate_run.py", "scripts\\validate_run.py",
    "scripts/archive_logs.py", "scripts\\archive_logs.py",
    "scripts/weekly_stats.py", "scripts\\weekly_stats.py",
    "scripts/ats_coverage.py", "scripts\\ats_coverage.py",
    "scripts/clean_generated.py", "scripts\\clean_generated.py",
    "scripts/lint_tables.py", "scripts\\lint_tables.py",
    "dashboard/sync.py", "dashboard\\sync.py",
    "dashboard/db.py", "dashboard\\db.py",
    "streamlit run",
)

READ_ONLY_STARTS = ("cat ", "head ", "tail ", "grep ", "rg ", "ls ", "dir ", "wc ",
                    "find ", "type ", "python -m py_compile", "git diff", "git log",
                    "git status", "git show")

FILE_TOOLS = ("write", "edit", "multiedit", "notebookedit", "apply_patch", "create_file",
              "str_replace")


def deny(reason):
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": reason,
    }}))
    sys.exit(0)


def main():
    try:
        payload = json.load(sys.stdin)
    except Exception:  # noqa: BLE001
        sys.exit(0)
    tool = (payload.get("tool_name") or "").lower()
    tin = payload.get("tool_input") or {}

    if any(t in tool for t in FILE_TOOLS):
        blob = json.dumps(tin)
        if PROTECTED.search(blob):
            deny("jobscout.db, dashboard/ and views/ are user-owned — the agents read them but never "
                 "write them. Statuses change in the dashboard; scripts/writeback.py brings them back.")
        sys.exit(0)

    if "bash" in tool or "shell" in tool or tool == "exec":
        cmd = tin.get("command") or ""
        if isinstance(cmd, list):
            cmd = " ".join(str(c) for c in cmd)
        if not PROTECTED.search(cmd):
            sys.exit(0)
        low = cmd.lower().strip()
        if any(m in cmd.replace("\\\\", "\\") for m in ALLOWED_MARKERS):
            sys.exit(0)
        if any(low.startswith(s) for s in READ_ONLY_STARTS) and not re.search(r"[>]|>>", cmd):
            sys.exit(0)
        deny("This command touches jobscout.db, dashboard/ or views/ — user-owned surfaces the agents "
             "must not modify directly. Use the sanctioned scripts (writeback/refresh/sync) instead.")
    sys.exit(0)


if __name__ == "__main__":
    main()
