#!/usr/bin/env python3
"""
PostToolUse hook (Claude Code + Codex): lint markdown tables right after an
agent edits one of the parsed log files, so corruption is fixed in the same
turn instead of weeks later.

Extracts the touched path(s) from the tool call JSON on stdin (file_path for
Claude Code's Write/Edit; '*** Update File:' lines inside Codex apply_patch
payloads), and runs scripts/lint_tables.py on any that the tracker parses.
Violations go to stderr with exit 2 — both harnesses feed that back to the model.
"""
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

LINTED = re.compile(r"logs[\\/][^\\/]+\.md$|resumes[\\/]resume_index\.md$", re.I)


def touched_paths(payload):
    tin = payload.get("tool_input") or {}
    paths = set()
    for key in ("file_path", "path", "notebook_path"):
        if tin.get(key):
            paths.add(str(tin[key]))
    blob = json.dumps(tin)
    for m in re.finditer(r"\*\*\* (?:Update|Add) File: ([^\\\"\n]+)", blob):
        paths.add(m.group(1).strip())
    return paths


def main():
    try:
        payload = json.load(sys.stdin)
    except Exception:  # noqa: BLE001
        sys.exit(0)
    targets = []
    for p in touched_paths(payload):
        if LINTED.search(p):
            full = p if os.path.isabs(p) else os.path.join(payload.get("cwd") or ROOT, p)
            if os.path.exists(full):
                targets.append(full)
    if not targets:
        sys.exit(0)
    r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "lint_tables.py")] + targets,
                       cwd=ROOT, capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        sys.stderr.write(r.stderr or r.stdout or "table lint failed")
        sys.exit(2)
    sys.exit(0)


if __name__ == "__main__":
    main()
