#!/usr/bin/env python3
"""
Stop hook (Claude Code + Codex): the session may not end with unpersisted logs.

Runs validate_run.py; on FAIL it returns {"decision": "block"} with the failure
list, forcing the model to actually append the missing signal/stale/pipeline
rows it claimed to have written (the system's documented failure mode).

Also enforces the knowledge-base ingest step: if today's primary-agent run file exists
but knowledge/log.md has no "## [YYYY-MM-DD] ingest |" line dated today, the
session is blocked until the KB is updated (see knowledge/KNOWLEDGE_BASE.md).
Codex sessions are exempt — Codex is read-only on knowledge/; Claude runs
second and owns ingest.

Loop guard: if the harness says a stop hook already fired this turn
(stop_hook_active), we do not block again — we surface the failures as a
system message instead so the session can end.
"""
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def kb_ingest_failure():
    """Today's primary-agent run file requires a matching ingest line in knowledge/log.md."""
    import datetime
    today = datetime.date.today().isoformat()
    import sys as _sys
    _sys.path.insert(0, os.path.join(ROOT, "scripts"))
    import jsconfig
    run_file = os.path.join(ROOT, "job_runs", jsconfig.PRIMARY, "job_scout_run_%s.md" % today)
    kb_log = os.path.join(ROOT, "knowledge", "log.md")
    if not os.path.exists(run_file) or not os.path.isdir(os.path.join(ROOT, "knowledge")):
        return None
    text = ""
    if os.path.exists(kb_log):
        with open(kb_log, encoding="utf-8") as fh:
            text = fh.read()
    if re.search(r"^## \[%s\] ingest \|" % re.escape(today), text, re.M):
        return None
    return ("[FAIL] knowledge/log.md has no '## [%s] ingest |' line, but today's primary-agent run file exists — "
            "run the KB ingest step (knowledge/KNOWLEDGE_BASE.md: update companies/synthesis/learnings, "
            "then append the dated ingest line)." % today)


def main():
    try:
        payload = json.load(sys.stdin)
    except Exception:  # noqa: BLE001 - no/invalid stdin when run by hand
        payload = {}

    r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "validate_run.py")],
                       cwd=ROOT, capture_output=True, text=True, timeout=120)
    kb_fail = kb_ingest_failure()
    if r.returncode == 0 and not kb_fail:
        sys.exit(0)

    out = r.stdout or ""
    fails = [ln.strip() for ln in out.splitlines() if "[FAIL]" in ln] if r.returncode != 0 else []

    # A missing run file only matters if that model actually logged leads today —
    # sessions that ran no search (maintenance, resume work) may end freely.
    def ignorable(fail):
        m = re.search(r"run file job_runs/(claude|codex)/", fail)
        return bool(m and "MISSING" in fail and ("pipeline: 0 source:%s leads" % m.group(1)) in out)

    fails = [f for f in fails if not ignorable(f)]
    if kb_fail:
        fails.append(kb_fail)
    if not fails:
        sys.exit(0)
    reason = ("validate_run.py reports unpersisted work — a run file claims writes the logs do not "
              "contain. Fix these, then finish:\n" + "\n".join(fails[:12]))
    if payload.get("stop_hook_active"):
        print(json.dumps({"systemMessage": "Stop allowed despite validation failures (loop guard). " + reason}))
        sys.exit(0)
    print(json.dumps({"decision": "block", "reason": reason}))
    sys.exit(0)


if __name__ == "__main__":
    main()
