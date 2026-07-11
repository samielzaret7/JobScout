#!/usr/bin/env python3
"""
lint_tables.py - catch markdown-table corruption the moment it is written.

The tracker (dashboard/sync.py) parses these tables; one malformed row means
silently dropped data (it has happened: a truncated signal-log row, a resume
index whose newest row sat above the separator). Wired into both agents'
PostToolUse hooks; also runnable by hand:

    python scripts/lint_tables.py logs/job_pipeline_log.md [more files...]

Checks per table block (consecutive | lines):
  * a separator row (|---|) must be row 2 of its block, nowhere else
  * every row has the same number of columns as the block's header
  * rows must end with a closing | (no truncated writes)
  * no prose lines wedged between table rows
  * notes-cell word ceilings on NEWLY WRITTEN rows (Date cell within the last
    3 days): pipeline User Notes <= 50 words, resume_index Notes <= 40 words —
    the full analysis belongs in the run file. Older rows are history and are
    only checked structurally.

Exit 0 = clean, exit 2 = violations (printed to stderr for the agent to fix).
"""
import datetime
import os
import re
import sys

RECENT_CUTOFF = (datetime.date.today() - datetime.timedelta(days=3)).isoformat()

NOTE_LIMITS = {  # basename -> (cell index, max words)
    "job_pipeline_log.md": (9, 50),
    "resume_index.md": (5, 40),
}


def is_sep(cells):
    return all(set(c.strip()) <= set("-: ") for c in cells) and any("-" in c for c in cells)


def lint_file(path):
    problems = []
    try:
        lines = open(path, encoding="utf-8").read().splitlines()
    except OSError as e:
        return ["%s: unreadable (%s)" % (path, e)]
    base = os.path.basename(path)
    note_rule = NOTE_LIMITS.get(base)

    block = []  # [(lineno, line)]

    def close_block():
        if len(block) < 2:
            block.clear()
            return
        header_cells = block[0][1].strip().strip("|").split("|")
        ncols = len(header_cells)
        for idx, (no, ln) in enumerate(block):
            s = ln.strip()
            cells = s.strip("|").split("|")
            if not s.endswith("|"):
                problems.append("%s:%d truncated table row (missing closing |): %r" % (base, no, s[:60]))
                continue
            if is_sep(cells):
                if idx != 1:
                    problems.append("%s:%d separator row must be directly under the header (found at row %d of its table)"
                                    % (base, no, idx + 1))
                continue
            if len(cells) != ncols:
                problems.append("%s:%d row has %d columns, table header has %d: %r"
                                % (base, no, len(cells), ncols, s[:60]))
                continue
            if note_rule and idx > 1:
                ci, maxw = note_rule
                row_date = cells[0].strip()
                is_recent = re.match(r"^\d{4}-\d{2}-\d{2}$", row_date) and row_date >= RECENT_CUTOFF
                if ci < len(cells) and is_recent:
                    words = len(re.findall(r"\S+", cells[ci]))
                    if words > maxw:
                        problems.append("%s:%d notes cell is %d words (max %d) — keep the analysis in the run file"
                                        % (base, no, words, maxw))
        block.clear()

    prev_was_row = False
    for no, ln in enumerate(lines, 1):
        s = ln.strip()
        if s.startswith("|"):
            block.append((no, ln))
            prev_was_row = True
        else:
            if prev_was_row and s and not s.startswith("#") and not s.startswith(">") \
                    and no < len(lines) and lines[no].strip().startswith("|"):
                problems.append("%s:%d prose line inside a table: %r" % (base, no, s[:60]))
            close_block()
            prev_was_row = False
    close_block()
    return problems


def main():
    files = sys.argv[1:]
    if not files:
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        files = [os.path.join(root, "logs", f) for f in
                 ("job_pipeline_log.md", "job_application_log.md", "requirements_signal_log.md",
                  "stale_and_excluded_links.md")] + [os.path.join(root, "resumes", "resume_index.md")]
    all_problems = []
    for f in files:
        if os.path.exists(f) and f.lower().endswith(".md"):
            all_problems += lint_file(f)
    if all_problems:
        print("markdown table lint FAILED (%d issue(s)) — fix before finishing:" % len(all_problems),
              file=sys.stderr)
        for p in all_problems:
            print("  " + p, file=sys.stderr)
        sys.exit(2)
    print("table lint: clean")


if __name__ == "__main__":
    main()
