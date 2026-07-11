"""SQLite layer for the Job Scout tracker. Pure data access - no UI here."""
import os
import re
import sqlite3
import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = os.environ.get("JOBSCOUT_DB", str(PROJECT_ROOT / "jobscout.db"))

STATUSES = ["New", "Applied", "Interviewing", "Rejected", "Offer",
            "No Longer Available", "Not Interested", "Duplicate", "Archived"]
ACTIVE_DEFAULT = ["New", "Applied", "Interviewing", "Offer"]

URL_RE = re.compile(r"https?://[^\s)|]+")
ATS = {"Greenhouse", "Lever", "Ashby", "Workday", "SmartRecruiters", "iCIMS",
       "Dayforce", "Y Combinator", "JobScore"}


# ---- candidates come from config.json at the project root ----
import json as _json


def _cfg_candidates():
    try:
        with open(str(PROJECT_ROOT / "config.json"), encoding="utf-8") as fh:
            cands = [c.strip() for c in _json.load(fh).get("candidates", []) if c.strip()]
            if cands:
                return tuple(c.split()[0] for c in cands)
    except (OSError, ValueError):
        pass
    return ("Alex",)


def now_iso():
    return datetime.datetime.now().isoformat(timespec="seconds")


def today_str():
    return datetime.date.today().isoformat()


# ---------- derivations / dedup ----------

def first_url(text):
    m = URL_RE.search(text or "")
    return m.group(0).rstrip(".,") if m else ""


def norm_url(url):
    if not url:
        return ""
    u = re.sub(r"^https?://", "", url.lower()).split("#")[0].split("?")[0]
    return u.rstrip("/")


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", (s or "").lower()).strip("-")


def cand_key(candidate):
    """Canonicalize candidate so 'Alex' and 'Alex Doe' match."""
    return slug((candidate or "").split()[0]) if candidate else ""


def cr_key(company, role, candidate):
    """Secondary dedup key: company + role + candidate (the automations' fallback).
    Strips parentheticals/suffixes and uses the candidate's first name."""
    comp = re.sub(r"\(.*?\)", "", company or "")
    comp = re.sub(r"\b(inc|llc|ltd|co|corp|holdings|allstate)\b", "", comp.lower())
    return "cr:" + slug(comp) + "|" + slug(role) + "|" + cand_key(candidate)


def dedup_key(url, company, role, candidate):
    """Primary dedup key: normalized URL; else the company+role+candidate key."""
    nu = norm_url(url)
    return ("url:" + nu) if nu else cr_key(company, role, candidate)


def derive_platform(url):
    host = re.sub(r"^https?://", "", (url or "")).split("/")[0].lower()
    table = {"greenhouse": "Greenhouse", "lever.co": "Lever", "ashbyhq": "Ashby",
             "myworkdayjobs": "Workday", "smartrecruiters": "SmartRecruiters",
             "icims": "iCIMS", "dayforcehcm": "Dayforce", "workatastartup": "Y Combinator",
             "jobscore": "JobScore", "linkedin": "LinkedIn", "indeed": "Indeed"}
    for k, v in table.items():
        if k in host:
            return v
    if not host:
        return "Unknown"
    return host.replace("www.", "").split(".")[0].title()


def is_ats(url):
    return derive_platform(url) in ATS


def derive_work_mode(text):
    t = (text or "").lower()
    if "hybrid" in t:
        return "Hybrid"
    if "remote" in t:
        return "Remote"
    if any(k in t for k in ("on-site", "onsite", "on site", "in-office", "in office", "in-person")):
        return "On-site"
    return "Unknown"


# ---------- schema ----------

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  dedup_key TEXT UNIQUE NOT NULL,
  cr_key TEXT,
  candidate TEXT,
  company TEXT,
  role_title TEXT,
  location TEXT,
  work_mode TEXT,
  platform TEXT,
  source_url TEXT,
  fit_tier TEXT,
  match_score INTEGER,
  status TEXT NOT NULL DEFAULT 'New',
  status_source TEXT NOT NULL DEFAULT 'scraper',
  notes TEXT DEFAULT '',
  scrape_note TEXT DEFAULT '',
  date_extracted TEXT,
  source_model TEXT,
  run_source TEXT,
  archived INTEGER NOT NULL DEFAULT 0,
  first_found_at TEXT,
  last_seen_at TEXT,
  last_updated_at TEXT,
  status_changed_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_jobs_date ON jobs(date_extracted);
CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status);
CREATE INDEX IF NOT EXISTS idx_jobs_company ON jobs(company);
CREATE INDEX IF NOT EXISTS idx_jobs_crkey ON jobs(cr_key);
CREATE TABLE IF NOT EXISTS status_history (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  job_id INTEGER NOT NULL,
  old_status TEXT,
  new_status TEXT,
  changed_at TEXT,
  note TEXT,
  FOREIGN KEY(job_id) REFERENCES jobs(id)
);
CREATE TABLE IF NOT EXISTS search_config (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  candidate TEXT NOT NULL,
  field TEXT NOT NULL,
  value TEXT NOT NULL,
  expires_on TEXT,
  updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_config_cf ON search_config(candidate, field);
"""


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_conn() as c:
        c.executescript(SCHEMA)


# ---------- writes ----------

def upsert_job(job, conn=None):
    """Insert a scraped job, or refresh scrape fields on an existing one (matched by
    URL key OR company+role+candidate key). Never clobbers user-edited status/notes."""
    own = conn is None
    conn = conn or get_conn()
    now = now_iso()
    ev = (job.get("date_extracted") or now)
    key = job["dedup_key"]
    ck = job.get("cr_key") or key
    row = conn.execute(
        "SELECT id,status,status_source,source_model,source_url,location,work_mode,fit_tier,scrape_note "
        "FROM jobs WHERE dedup_key=? OR cr_key=? LIMIT 1",
        (key, ck)).fetchone()
    if row is None:
        conn.execute("""INSERT INTO jobs
          (dedup_key,cr_key,candidate,company,role_title,location,work_mode,platform,source_url,
           fit_tier,match_score,status,status_source,notes,scrape_note,date_extracted,
           source_model,run_source,archived,first_found_at,last_seen_at,last_updated_at,status_changed_at)
          VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
          (key, ck, job.get("candidate"), job.get("company"), job.get("role_title"),
           job.get("location"), job.get("work_mode"), job.get("platform"), job.get("source_url"),
           job.get("fit_tier"), job.get("match_score"), job.get("status", "New"), "scraper",
           "", job.get("scrape_note", ""), job.get("date_extracted"),
           job.get("source_model"), job.get("run_source"), 0, ev, now, now, ev))
        jid = conn.execute("SELECT id FROM jobs WHERE dedup_key=?", (key,)).fetchone()[0]
        conn.execute("INSERT INTO status_history(job_id,old_status,new_status,changed_at,note) VALUES (?,?,?,?,?)",
                     (jid, None, job.get("status", "New"), ev, "first found (scraper)"))
    else:
        (jid, cur_status, status_source, cur_model, cur_url,
         cur_loc, cur_mode, cur_tier, cur_note) = row
        merged_model = cur_model
        nm = job.get("source_model")
        if nm and cur_model and nm not in cur_model:
            merged_model = "both"
        elif nm and not cur_model:
            merged_model = nm
        # keep the most authoritative link (ATS deep link beats a generic careers URL)
        best_url = cur_url
        if job.get("source_url") and is_ats(job["source_url"]) and not is_ats(cur_url or ""):
            best_url = job["source_url"]

        # an empty/Unknown incoming value must not wipe a known one (the application
        # log carries no location/tier, but syncs after the pipeline every run)
        def keep(new, cur, blank=("", None, "Unknown")):
            return cur if (new in blank and cur not in blank) else new
        conn.execute("""UPDATE jobs SET company=?,role_title=?,location=?,work_mode=?,platform=?,
            source_url=?,fit_tier=?,match_score=COALESCE(?,match_score),scrape_note=?,source_model=?,
            run_source=?,last_seen_at=?,last_updated_at=? WHERE id=?""",
          (job.get("company"), job.get("role_title"),
           keep(job.get("location"), cur_loc), keep(job.get("work_mode"), cur_mode),
           derive_platform(best_url), best_url, keep(job.get("fit_tier"), cur_tier),
           job.get("match_score"), keep(job.get("scrape_note", ""), cur_note),
           merged_model, job.get("run_source"), now, now, jid))
        new_status = job.get("status")
        if status_source == "scraper" and new_status and new_status != cur_status:
            conn.execute("UPDATE jobs SET status=?,status_changed_at=? WHERE id=?", (new_status, ev, jid))
            conn.execute("INSERT INTO status_history(job_id,old_status,new_status,changed_at,note) VALUES (?,?,?,?,?)",
                         (jid, cur_status, new_status, ev, "scraper update"))
    if own:
        conn.commit()
        conn.close()


def update_status(job_id, new_status, note=None):
    with get_conn() as c:
        now = now_iso()
        r = c.execute("SELECT status FROM jobs WHERE id=?", (job_id,)).fetchone()
        old = r[0] if r else None
        if old == new_status:
            return
        c.execute("UPDATE jobs SET status=?,status_source='user',status_changed_at=?,last_updated_at=? WHERE id=?",
                  (new_status, now, now, job_id))
        c.execute("INSERT INTO status_history(job_id,old_status,new_status,changed_at,note) VALUES (?,?,?,?,?)",
                  (job_id, old, new_status, now, note or "user update"))


def update_notes(job_id, notes):
    with get_conn() as c:
        c.execute("UPDATE jobs SET notes=?,last_updated_at=? WHERE id=?",
                  (notes, now_iso(), job_id))


def set_archived(job_id, value):
    with get_conn() as c:
        c.execute("UPDATE jobs SET archived=?,last_updated_at=? WHERE id=?",
                  (1 if value else 0, now_iso(), job_id))


def load_df():
    import pandas as pd
    with get_conn() as c:
        return pd.read_sql_query("SELECT * FROM jobs", c)


def history_df(job_id):
    import pandas as pd
    with get_conn() as c:
        return pd.read_sql_query(
            "SELECT old_status,new_status,changed_at,note FROM status_history WHERE job_id=? ORDER BY id", c, params=(job_id,))


def metrics():
    t = today_str()
    with get_conn() as c:
        def q(sql, args=()):
            return c.execute(sql, args).fetchone()[0]
        return {
            "found_today": q("SELECT COUNT(*) FROM jobs WHERE date_extracted=?", (t,)),
            "applied_today": q("SELECT COUNT(DISTINCT job_id) FROM status_history WHERE new_status='Applied' AND substr(changed_at,1,10)=?", (t,)),
            "total_applied": q("SELECT COUNT(*) FROM jobs WHERE status='Applied'"),
            "new_pending": q("SELECT COUNT(*) FROM jobs WHERE status='New' AND archived=0"),
            "interviewing": q("SELECT COUNT(*) FROM jobs WHERE status='Interviewing'"),
            "rejections": q("SELECT COUNT(*) FROM jobs WHERE status='Rejected'"),
            "offers": q("SELECT COUNT(*) FROM jobs WHERE status='Offer'"),
        }


# ---------- search config (dashboard-editable targeting parameters) ----------
# One row per change; the effective value of (candidate, field) is the NEWEST
# non-expired row. Overrides carry expires_on so "temporary" reverts itself.

CANDIDATES = _cfg_candidates()
CANDIDATE_FIELDS = ("seeking", "term", "geos", "comp_floor",
                    "priority_lanes", "deprioritize", "note")
GLOBAL_FIELDS = ("lead_cap", "shortlist_n", "reverify_days")

SEED_CONFIG = [
    # (candidate, field, value, expires_on)
    ("global", "lead_cap", "5", None),
    ("global", "shortlist_n", "3", None),
    ("global", "reverify_days", "7", None),
] + [
    (cand, field, "", None)
    for cand in CANDIDATES
    for field in ("seeking", "term", "geos", "comp_floor",
                  "priority_lanes", "deprioritize", "note")
]


def set_config(candidate, field, value, expires_on=None):
    with get_conn() as c:
        c.execute("INSERT INTO search_config(candidate,field,value,expires_on,updated_at) VALUES (?,?,?,?,?)",
                  (candidate, field, value, expires_on or None, now_iso()))


def seed_config_if_empty():
    with get_conn() as c:
        if c.execute("SELECT COUNT(*) FROM search_config").fetchone()[0]:
            return False
        now = now_iso()
        c.executemany("INSERT INTO search_config(candidate,field,value,expires_on,updated_at) VALUES (?,?,?,?,?)",
                      [(cand, f, v, exp, now) for cand, f, v, exp in SEED_CONFIG])
    return True


def effective_config(on_date=None):
    """{candidate: {field: (value, expires_on, updated_at)}} — newest non-expired row wins."""
    on_date = on_date or today_str()
    out = {}
    with get_conn() as c:
        rows = c.execute(
            "SELECT candidate,field,value,expires_on,updated_at FROM search_config ORDER BY id").fetchall()
    for cand, field, value, exp, upd in rows:
        if exp and exp < on_date:
            continue
        out.setdefault(cand, {})[field] = (value, exp, upd)
    return out


def config_history(candidate=None):
    q = "SELECT candidate,field,value,expires_on,updated_at FROM search_config"
    args = ()
    if candidate:
        q += " WHERE candidate=?"
        args = (candidate,)
    with get_conn() as c:
        return c.execute(q + " ORDER BY id DESC", args).fetchall()


# ---------- generated context files (the models' token-efficient load path) ----------

def generate_search_config_md(root=None):
    """Write context/search_config.md — the ONLY dynamic targeting file the models read."""
    root = Path(root or PROJECT_ROOT)
    cfg = effective_config()
    g = cfg.get("global", {})

    def val(cand, field, default=""):
        return cfg.get(cand, {}).get(field, (default, None, None))[0]

    L = ["# Active Search Parameters",
         "",
         "**GENERATED from jobscout.db — edit via the dashboard's ⚙️ Search Config tab, never by hand.**",
         "Generated %s. These parameters OVERRIDE any targeting in `context/candidate_profiles.md`. "
         "Stable rules (tiers, verification, output format) stay in `context/job_search_rules.md`." % today_str(),
         "",
         "## Global",
         "- New-lead cap per Claude run: %s · Apply-Today shortlist: top %s · Re-Verify By: found + %s days"
         % (val("global", "lead_cap", "5"), val("global", "shortlist_n", "3"), val("global", "reverify_days", "7"))]
    for cand in CANDIDATES:
        seeking = val(cand, "seeking")
        term = val(cand, "term")
        head = "## %s — %s" % (cand, seeking) + (" (%s)" % term if term else "")
        L += ["", head]
        for field, label in (("geos", "Geographies"), ("comp_floor", "Compensation"),
                             ("priority_lanes", "Priority lanes"), ("deprioritize", "De-prioritize")):
            v = val(cand, field)
            if v:
                L.append("- %s: %s" % (label, v))
        note, exp, _ = cfg.get(cand, {}).get("note", ("", None, None))
        if note:
            L.append("- Override%s: %s" % (" (expires %s)" % exp if exp else "", note))
    L.append("")
    out = root / "context" / "search_config.md"
    out.write_text("\n".join(L), encoding="utf-8")
    return str(out)


def generate_known_leads_index(root=None):
    """Write context/known_leads_index.md — permanent one-line-per-lead dedup memory.

    Covers every job ever ingested into the DB plus the stale/excluded table, so the
    agents can recognize any previously-seen lead without re-reading the full history."""
    root = Path(root or PROJECT_ROOT)
    with get_conn() as c:
        rows = c.execute(
            "SELECT candidate,company,role_title,status,source_url,date_extracted "
            "FROM jobs ORDER BY candidate,company,role_title").fetchall()
    L = ["# Known Leads Index",
         "",
         "**GENERATED — do not hand-edit.** One line per lead ever seen (all statuses + stale/excluded).",
         "Dedup rule: skip any find matching a row here by normalized URL, or by company+role+candidate,",
         "unless the status is Stale/Excluded AND the posting is freshly re-verified live on the employer board.",
         "Generated %s." % today_str(),
         "",
         "| Candidate | Company | Role | Status | URL | Date |",
         "|---|---|---|---|---|---|"]
    seen = set()
    for cand, comp, role, status, url, date in rows:
        k = (norm_url(url), slug(comp), slug(role), cand_key(cand))
        if k in seen:
            continue
        seen.add(k)
        L.append("| %s | %s | %s | %s | %s | %s |" % (
            (cand or "").split()[0] if cand else "—", comp or "—",
            (role or "—").replace("|", "/"), status or "—", url or "—", date or "—"))
    # fold in the stale/excluded table (those leads are not in the DB)
    stale = root / "logs" / "stale_and_excluded_links.md"
    if stale.exists():
        for line in stale.read_text(encoding="utf-8").splitlines():
            s = line.strip()
            if not s.startswith("|") or s.startswith("|-") or s.startswith("| Company"):
                continue
            cells = [c.strip() for c in s.strip("|").split("|")]
            if len(cells) >= 2 and set(cells[0]) - set("-: "):
                url = first_url(s)
                k = (norm_url(url), slug(cells[0]), slug(cells[1]), "")
                if k in seen:
                    continue
                seen.add(k)
                L.append("| — | %s | %s | Stale/Excluded | %s | %s |" % (
                    cells[0], cells[1] or "—", url or "—",
                    cells[3] if len(cells) > 3 else "—"))
    L.append("")
    out = root / "context" / "known_leads_index.md"
    out.write_text("\n".join(L), encoding="utf-8")
    return str(out)


def regenerate_context_files(root=None):
    seed_config_if_empty()
    return generate_search_config_md(root), generate_known_leads_index(root)


if __name__ == "__main__":
    init_db()
    print("DB ready at", DB_PATH)
