#!/usr/bin/env python3
"""
archive_logs.py - keep the agents' per-run context small without losing history.

Two moves, both loss-free (full rows/sections are preserved under logs/archive/,
and the DB + context/known_leads_index.md keep the permanent dedup memory):

  1. job_pipeline_log.md: rows whose Status is resolved (Applied, Expired,
     User Skipped) move to logs/archive/job_pipeline_resolved.md. The active file
     keeps only Pending Apply / Hold — Verify rows the agents must act on.
  2. requirements_signal_log.md: weekly sections older than the previous ISO week
     (and dated note sections older than 14 days) move to
     logs/archive/requirements_signal_archive.md. The weekly review only ever
     compares the current week against the last one.

    python scripts/archive_logs.py            # apply
    python scripts/archive_logs.py --dry-run  # report only

Idempotent; called automatically by scripts/writeback.py and scripts/refresh.py.
"""
import datetime
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOGS = os.path.join(ROOT, "logs")
ARCH = os.path.join(LOGS, "archive")
PIPELINE = os.path.join(LOGS, "job_pipeline_log.md")
SIGNAL = os.path.join(LOGS, "requirements_signal_log.md")
PIPE_ARCH = os.path.join(ARCH, "job_pipeline_resolved.md")
SIG_ARCH = os.path.join(ARCH, "requirements_signal_archive.md")

RESOLVED = ("Applied", "Expired", "User Skipped")
TABLE_HEADER = ("| Date Found | Run Source | Company | Role | Location | Link | "
                "Fit Tier | Fit Score | Status | User Notes | Re-Verify By |")
TABLE_SEP = "|---|---|---|---|---|---|---|---|---|---|---|"

PIPE_ARCH_HEADER = """# Archived Pipeline Rows (resolved)

Rows moved out of `logs/job_pipeline_log.md` once their Status became Applied,
Expired, or User Skipped. Moved automatically by `scripts/archive_logs.py` —
nothing is deleted. The permanent dedup memory the agents read is
`context/known_leads_index.md`; this file keeps the full original rows.
"""

SIG_ARCH_HEADER = """# Archived Requirement-Signal Weeks

Weekly sections rotated out of `logs/requirements_signal_log.md` by
`scripts/archive_logs.py` (the active file keeps the current + previous week).
"""


def read(path):
    try:
        return open(path, encoding="utf-8").read()
    except OSError:
        return ""


def is_resolved(status):
    return any(status.startswith(s) for s in RESOLVED)


def prune_pipeline(dry):
    text = read(PIPELINE)
    if not text:
        return 0
    arch = read(PIPE_ARCH)
    arch_lines = set(arch.splitlines())
    out, moved = [], {}          # section -> [rows]
    section = None
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("## "):
            section = s[3:].strip()
        cells = s.strip("|").split("|") if s.startswith("|") else None
        if (cells and len(cells) == 11 and "---" not in s
                and cells[0].strip() != "Date Found"
                and is_resolved(cells[8].strip())):
            moved.setdefault(section or "Unsectioned", []).append(line)
            continue
        out.append(line)
    n = sum(len(v) for v in moved.values())
    if not n or dry:
        if n:
            print("[pipeline] would archive %d resolved row(s)" % n)
        return n

    # append to archive, grouped under matching section headers
    if not arch:
        arch = PIPE_ARCH_HEADER
    for section, rows in moved.items():
        header = "## " + section
        if header not in arch:
            arch += "\n%s\n\n%s\n%s\n" % (header, TABLE_HEADER, TABLE_SEP)
        insert_at = arch.index(header)
        # append right after this section's separator line
        sep_at = arch.index(TABLE_SEP, insert_at) + len(TABLE_SEP)
        new_rows = "\n".join(r for r in rows if r not in arch_lines)
        if new_rows:
            arch = arch[:sep_at] + "\n" + new_rows + arch[sep_at:]
    os.makedirs(ARCH, exist_ok=True)
    open(PIPE_ARCH, "w", encoding="utf-8").write(arch if arch.endswith("\n") else arch + "\n")
    open(PIPELINE, "w", encoding="utf-8").write("\n".join(out) + "\n")
    print("[pipeline] archived %d resolved row(s) -> logs/archive/job_pipeline_resolved.md" % n)
    return n


def week_key(title):
    m = re.search(r"(\d{4})-W(\d{2})", title)
    return (int(m.group(1)), int(m.group(2))) if m else None


def date_key(title):
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", title)
    return datetime.date(*map(int, m.groups())) if m else None


def rotate_signal_log(dry):
    text = read(SIGNAL)
    if not text:
        return 0
    today = datetime.date.today()
    iso = today.isocalendar()
    this_week = (iso[0], iso[1])
    prev = today - datetime.timedelta(days=7)
    prev_week = (prev.isocalendar()[0], prev.isocalendar()[1])
    keep_weeks = {this_week, prev_week}

    parts = re.split(r"(?m)^(## .*)$", text)
    head, sections = parts[0], []
    for i in range(1, len(parts), 2):
        sections.append((parts[i].strip(), parts[i + 1] if i + 1 < len(parts) else ""))

    kept, moved = [], []
    for title, body in sections:
        wk = week_key(title)
        dk = date_key(title[3:].strip())
        old_week = wk is not None and wk not in keep_weeks
        old_note = wk is None and dk is not None and (today - dk).days > 14
        (moved if (old_week or old_note) else kept).append((title, body))

    if not moved:
        return 0
    if dry:
        print("[signals ] would archive %d section(s): %s"
              % (len(moved), ", ".join(t for t, _ in moved)))
        return len(moved)

    arch = read(SIG_ARCH) or SIG_ARCH_HEADER
    for title, body in moved:
        if title in arch:
            continue
        arch += "\n" + title + body.rstrip() + "\n"
    os.makedirs(ARCH, exist_ok=True)
    open(SIG_ARCH, "w", encoding="utf-8").write(arch)
    new_text = head + "".join(t + b for t, b in kept)
    open(SIGNAL, "w", encoding="utf-8").write(new_text if new_text.endswith("\n") else new_text + "\n")
    print("[signals ] archived %d week/note section(s) -> logs/archive/requirements_signal_archive.md"
          % len(moved))
    return len(moved)


def main():
    dry = "--dry-run" in sys.argv
    n = prune_pipeline(dry) + rotate_signal_log(dry)
    if not n:
        print("archive_logs: nothing to move.")


if __name__ == "__main__":
    main()
