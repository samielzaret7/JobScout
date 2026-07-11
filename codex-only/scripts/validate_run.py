#!/usr/bin/env python3
"""
validate_run.py - check that a day's Claude + Codex runs actually wrote everything
the instructions require. No AI model, instant. Run after both automations finish:

    python scripts/validate_run.py            # validates today
    python scripts/validate_run.py 2026-06-04 # validates a specific date

It flags the failure modes seen in real runs: signals named in the run file but never
appended to the signal log, a missing Codex consolidation block, stale items the
run file claims but didn't persist, and active leads past their Re-Verify By date.
Exit code is non-zero if anything FAILs.
"""
import os

import jsconfig
import re
import sys
import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # project root (this file lives in scripts/)
LOGS = os.path.join(ROOT, "logs")
RUNS = os.path.join(ROOT, "job_runs")


def read(*parts):
    p = os.path.join(*parts)
    try:
        return open(p, encoding="utf-8").read()
    except OSError:
        return ""


def strip_parens(s):
    return re.sub(r"\(.*?\)", "", s or "").strip()


def pipeline_leads(pipeline, model, date):
    """Companies the model added/promoted on `date`, read from the pipeline tables."""
    out = []
    for line in pipeline.splitlines():
        if not line.startswith("|") or ("source: " + model) not in line:
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) >= 3 and cells[0] == date:
            out.append(cells[2])  # Date | Run Source | Company | ...
    return out


def check_model(model, date, pipeline, signal, stale, consol):
    runfile = "job_scout_run_%s.md" % date
    rf_text = read(RUNS, model, runfile)
    res = []  # (level, message)

    leads = pipeline_leads(pipeline, model, date)

    # A missing run file is only a FAIL if the model actually logged leads today —
    # fresh installs and no-search sessions (maintenance, resume work) stay green.
    rf_level = "PASS" if rf_text else ("FAIL" if leads else "WARN")
    res.append((rf_level,
                "run file job_runs/%s/%s %s" % (model, runfile,
                "exists" if rf_text else "MISSING (ok: no leads logged today)" if not leads else "MISSING")))
    if leads:
        res.append(("PASS", "pipeline: %d source:%s lead(s) dated %s — %s"
                    % (len(leads), model, date, ", ".join(leads))))
    else:
        res.append(("WARN", "pipeline: 0 source:%s leads dated %s "
                    "(ok only if the model genuinely added nothing new)" % (model, date)))

    # signal rows must exist for each lead the model put in the pipeline
    missing = [c for c in leads if strip_parens(c).lower() not in signal.lower()]
    if leads:
        if missing:
            res.append(("FAIL", "requirements_signal_log.md missing signal rows for: " + ", ".join(missing)))
        else:
            res.append(("PASS", "signal log has rows for all %d lead(s)" % len(leads)))

    # The reconciling model must append a dated reconciliation block
    # (since the 2026-06 order flip, Claude runs second and reconciles; before that it was Codex)
    if model == "claude":
        if re.search(r"^##\s*" + re.escape(date) + r"\b.*reconcil", consol, re.M | re.I):
            res.append(("PASS", "consolidation_log.md has a '## %s … reconciliation' block" % date))
        else:
            res.append(("WARN", "consolidation_log.md has NO '## %s … reconciliation' block "
                        "(FAIL if Claude ran today and Codex found leads to reconcile)" % date))
    if model == "codex":
        if re.search(r"^##\s*" + re.escape(date) + r"\b.*reconcil", consol, re.M | re.I):
            res.append(("INFO", "consolidation_log.md reconciliation block found for %s" % date))

    # stale: informational — how many places reference this date (eyeball vs the run file)
    n_stale = len(re.findall(re.escape(date), stale))
    res.append(("INFO", "stale_and_excluded_links.md references %s in %d place(s) "
                "(compare against the run file's stale list)" % (date, n_stale)))
    return res


def check_freshness(pipeline, date):
    """WARN for every active lead whose Re-Verify By date has passed.

    A stale lead wastes an application or a tailoring run — postings die fast
    (observed: 6 of 8 early Codex leads dead within a week)."""
    res = []
    overdue = []
    for line in pipeline.splitlines():
        if not line.startswith("|") or "---" in line:
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) != 11 or cells[0] == "Date Found":
            continue
        status, reverify = cells[8], cells[10]
        if status not in ("Pending Apply", "Hold — Verify", "Hold - Verify"):
            continue
        if re.match(r"^\d{4}-\d{2}-\d{2}$", reverify) and reverify < date:
            overdue.append("%s — %s (re-verify was due %s)" % (cells[2], cells[3], reverify))
    if overdue:
        res.append(("WARN", "%d active lead(s) OVERDUE for re-verification — re-verify before applying or tailoring:" % len(overdue)))
        for o in overdue:
            res.append(("WARN", "  " + o))
    else:
        res.append(("PASS", "no active leads past their Re-Verify By date"))
    return res


def main():
    date = sys.argv[1] if len(sys.argv) > 1 else datetime.date.today().isoformat()
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", date):
        sys.exit("Usage: python scripts/validate_run.py [YYYY-MM-DD]")
    pipeline = read(LOGS, "job_pipeline_log.md")
    # resolved rows are pruned into logs/archive/ by archive_logs.py — include them
    # so a lead found and applied the same day still counts as written
    pipeline_all = pipeline + "\n" + read(LOGS, "archive", "job_pipeline_resolved.md")
    signal = read(LOGS, "requirements_signal_log.md") \
        + "\n" + read(LOGS, "archive", "requirements_signal_archive.md")
    stale = read(LOGS, "stale_and_excluded_links.md")
    consol = read(LOGS, "consolidation_log.md")

    print("Job Scout — run validation for %s" % date)
    print("=" * 48)
    fails = warns = 0
    for model in jsconfig.AGENTS:
        print("\n%s" % model.upper())
        for level, msg in check_model(model, date, pipeline_all, signal, stale, consol):
            print("  [%s] %s" % (level, msg))
            fails += level == "FAIL"
            warns += level == "WARN"
    print("\nFRESHNESS")
    for level, msg in check_freshness(pipeline, date):
        print("  [%s] %s" % (level, msg))
        fails += level == "FAIL"
        warns += level == "WARN"
    print("\n" + "=" * 48)
    print("SUMMARY: %d FAIL, %d WARN" % (fails, warns)
          + ("  — all good!" if fails == 0 else "  — fix the FAIL items (a model wrote it in its run file but not the log)."))
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
