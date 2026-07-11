"""Ingest the automations' markdown logs into SQLite (the scraper -> DB step).

Reads job_pipeline_log.md (active leads + Codex net-new) and job_application_log.md
(authoritative applied/rejected statuses), dedupes, and upserts into jobs.
User-edited statuses/notes are preserved. Run after each scrape:
    python sync.py
"""
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import db  # noqa: E402

ROOT = db.PROJECT_ROOT
PIPELINE = ROOT / "logs" / "job_pipeline_log.md"
APPLOG = ROOT / "logs" / "job_application_log.md"


def valid_date(v):
    v=(v or "").strip()
    return v if re.match(r"^\d{4}-\d{2}-\d{2}$", v) else None


def _is_sep(cells):
    return all(set(c.strip()) <= set("-: ") for c in cells) and any("-" in c for c in cells)


def parse_md_tables(path, section_map=True):
    """Yield (section, row_dict) for every data row of every markdown table."""
    if not path.exists():
        return
    section, headers = None, None
    for line in open(path, encoding="utf-8"):
        s = line.strip()
        if s.startswith("## "):
            t = s[3:].lower()
            if not section_map:
                section = None
            elif "codex-sourced" in t:
                section = "codex"
            else:
                section = next((c for c in db.CANDIDATES if t.startswith(c.lower())), None)
            headers = None
            continue
        if not s.startswith("|"):
            continue  # blank/prose line: skip WITHOUT resetting headers (tolerate stray blanks inside a table)
        cells = [c.strip() for c in s.strip("|").split("|")]
        if _is_sep(cells):
            continue
        if ("Company" in cells and "Role" in cells) or ("Company" in cells and "Date Applied" in cells):
            headers = cells  # (re)acquire a header row, even if one is already set (handles duplicate/second headers)
            continue
        if headers is None or len(cells) != len(headers):
            continue
        yield section, dict(zip(headers, cells))


def map_pipeline_status(s):
    s = (s or "").lower()
    if "applied" in s:
        return "Applied"
    if "expired" in s:
        return "Archived"
    if "skipped" in s:
        return "Not Interested"
    return "New"  # pending apply / hold / needs re-verify all start as New


def map_app_status(s):
    s = (s or "").lower()
    if "reject" in s:
        return "Rejected"
    if "offer" in s:
        return "Offer"
    if any(k in s for k in ("assessment", "interview", "vetting", "screen", "recruiter")):
        return "Interviewing"
    if "applied" in s:
        return "Applied"
    return "Applied"


def job_from_pipeline(section, row):
    candidate = row.get("Candidate") or (section if section in db.CANDIDATES else "")
    company = row.get("Company", "").strip()
    role = row.get("Role", "").strip()
    if not company or company.startswith("---"):
        return None
    url = db.first_url(row.get("Link", ""))
    note = row.get("User Notes", "") or row.get("Comp", "")
    model = "codex" if (section == "codex" or "source: codex" in note.lower()) else "claude"
    score = None
    m = re.search(r"\d+", row.get("Fit Score", ""))
    if m:
        score = int(m.group(0))
    return {
        "candidate": candidate, "company": company, "role_title": role,
        "location": row.get("Location", ""), "source_url": url,
        "fit_tier": row.get("Fit Tier", ""), "match_score": score,
        "status": map_pipeline_status(row.get("Status", "")),
        "scrape_note": note, "date_extracted": valid_date(row.get("Date Found")),
        "source_model": model,
        "run_source": row.get("Run Source") or row.get("Source Run (Codex)") or "job_pipeline_log.md",
        "work_mode": db.derive_work_mode(row.get("Location", "") + " " + note),
        "platform": db.derive_platform(url),
        "dedup_key": db.dedup_key(url, company, role, candidate),
        "cr_key": db.cr_key(company, role, candidate),
    }


def job_from_applog(row):
    company = row.get("Company", "").strip()
    role = row.get("Role", "").strip()
    candidate = row.get("Candidate", "").strip()
    if not company:
        return None
    url = db.first_url(row.get("Link", ""))
    note = row.get("Notes", "")
    return {
        "candidate": candidate, "company": company, "role_title": role,
        "location": "", "source_url": url, "fit_tier": "", "match_score": None,
        "status": map_app_status(row.get("Status", "")),
        "scrape_note": note, "date_extracted": valid_date(row.get("Date Applied")),
        "source_model": None, "run_source": "job_application_log.md",
        "work_mode": db.derive_work_mode(note), "platform": db.derive_platform(url),
        "dedup_key": db.dedup_key(url, company, role, candidate),
        "cr_key": db.cr_key(company, role, candidate),
    }


def main():
    db.init_db()
    conn = db.get_conn()
    n_pipe = n_app = 0
    for section, row in parse_md_tables(PIPELINE):
        job = job_from_pipeline(section, row)
        if job:
            db.upsert_job(job, conn=conn)
            n_pipe += 1
    for _, row in parse_md_tables(APPLOG):
        if "Date Applied" in row or "Candidate" in row:
            job = job_from_applog(row)
            if job:
                db.upsert_job(job, conn=conn)
                n_app += 1
    conn.commit()
    total = conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]
    conn.close()
    print("Synced %d pipeline rows + %d application rows -> %d unique jobs in DB" % (n_pipe, n_app, total))
    try:
        cfg, idx = db.regenerate_context_files()
        print("Regenerated %s and %s" % (os.path.relpath(cfg, ROOT), os.path.relpath(idx, ROOT)))
    except Exception as e:  # noqa: BLE001 - context files are derived; never fail the sync
        print("Context-file regeneration skipped:", e)


if __name__ == "__main__":
    main()
