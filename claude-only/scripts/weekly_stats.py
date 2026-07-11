#!/usr/bin/env python3
"""
weekly_stats.py - compute the week's outcome numbers so the Friday review only
has to interpret them (no AI, no tokens spent on arithmetic).

Reads jobscout.db (jobs + status_history), logs/job_application_log.md (Response
column) and resumes/resume_index.md (ATS Coverage column), and writes
weekly_analysis/weekly_stats_YYYY-W##.md with:

  * applications / responses / rejections this week, with days-to-response
  * conversion by lane (Automation-RPA / QA-Testing / Implementation-Support /
    Data-Analytics / SWE-Backend), all-time and this week
  * ATS coverage vs outcome for every application with a scored resume
  * follow-up list: Applied > 14 days ago with no response
  * active leads overdue for re-verification

    python scripts/weekly_stats.py               # current ISO week
    python scripts/weekly_stats.py 2026-06-26    # week containing that date
"""
import datetime
import os
import re
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "jobscout.db")
APPLOG = os.path.join(ROOT, "logs", "job_application_log.md")
PIPELINE = os.path.join(ROOT, "logs", "job_pipeline_log.md")
RESUME_INDEX = os.path.join(ROOT, "resumes", "resume_index.md")
OUTDIR = os.path.join(ROOT, "weekly_analysis")

LANES = [  # first match wins
    ("Automation / RPA", ("rpa", "automation engineer", "automation developer", "automation anywhere",
                          "workflow automation", "process automation", "ai automation", "agentic")),
    ("QA / Testing", ("qa", "test", "sqa", "quality")),
    ("Implementation / Support", ("implementation", "solutions", "support", "consultant",
                                  "technical account", "customer", "forward deployed", "enablement")),
    ("Data / Analytics", ("data", "analytics", "etl", "database", "bi ")),
    ("SWE / Backend", ("software", "backend", "engineer", "developer", "swe")),
]


def lane_of(role):
    r = (role or "").lower()
    for lane, keys in LANES:
        if any(k in r for k in keys):
            return lane
    return "Other"


def norm(s):
    return re.sub(r"\W+", "", (s or "").lower())


def week_bounds(date):
    monday = date - datetime.timedelta(days=date.weekday())
    return monday, monday + datetime.timedelta(days=6)


def parse_applog():
    """Rows of the 9-column application log as dicts."""
    rows = []
    if not os.path.exists(APPLOG):
        return rows
    for ln in open(APPLOG, encoding="utf-8"):
        s = ln.strip()
        if not s.startswith("|"):
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if len(cells) != 9 or cells[0] == "Date Applied" or set(cells[0]) <= set("-: "):
            continue
        rows.append(dict(zip(("date", "candidate", "company", "role", "link",
                              "status", "resume", "response", "notes"), cells)))
    return rows


def parse_resume_index():
    """{norm(company-ish token): ATS %} from resume_index.md rows."""
    out = {}
    if not os.path.exists(RESUME_INDEX):
        return out
    for ln in open(RESUME_INDEX, encoding="utf-8"):
        s = ln.strip()
        if not s.startswith("| 2"):  # data rows start with a date
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if len(cells) < 5:
            continue
        m = re.search(r"(\d{1,3})\s*%", cells[4])
        if m:
            out[norm(cells[2].split("—")[0].split("-")[0])] = int(m.group(1))
    return out


def response_days(row):
    m = re.search(r"(\d{4}-\d{2}-\d{2})", row["response"])
    if not m or not re.match(r"^\d{4}-\d{2}-\d{2}$", row["date"]):
        return None
    return (datetime.date.fromisoformat(m.group(1)) - datetime.date.fromisoformat(row["date"])).days


def overdue_leads(today):
    out = []
    if not os.path.exists(PIPELINE):
        return out
    for ln in open(PIPELINE, encoding="utf-8"):
        s = ln.strip()
        if not s.startswith("|") or "---" in s:
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if len(cells) != 11 or cells[0] == "Date Found":
            continue
        if cells[8] in ("Pending Apply", "Hold — Verify", "Hold - Verify") \
                and re.match(r"^\d{4}-\d{2}-\d{2}$", cells[10]) and cells[10] < today.isoformat():
            out.append("%s — %s (due %s, %s)" % (cells[2], cells[3], cells[10], cells[8]))
    return out


def main():
    ref = datetime.date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else datetime.date.today()
    monday, sunday = week_bounds(ref)
    iso = ref.isocalendar()
    tag = "%d-W%02d" % (iso[0], iso[1])
    in_week = lambda d: bool(re.match(r"^\d{4}-\d{2}-\d{2}$", d or "")) and monday.isoformat() <= d <= sunday.isoformat()

    apps = parse_applog()
    ats = parse_resume_index()
    week_apps = [a for a in apps if in_week(a["date"])]
    responded = [a for a in apps if a["response"] not in ("—", "-", "")]
    week_responses = [a for a in responded if any(in_week(m) for m in re.findall(r"\d{4}-\d{2}-\d{2}", a["response"]))]

    con = sqlite3.connect("file:%s?mode=ro" % DB.replace("\\", "/"), uri=True)
    interviews = con.execute("SELECT COUNT(*) FROM jobs WHERE status IN ('Interviewing','Offer')").fetchone()[0]
    con.close()

    L = ["# Weekly Stats — %s (%s → %s)" % (tag, monday, sunday),
         "",
         "Generated %s by `scripts/weekly_stats.py` (no AI). The Friday review interprets these numbers —"
         % datetime.date.today().isoformat(),
         "see the weekly-review section of `instructions/INSTRUCTIONS_JOBSEARCH.md`.",
         "",
         "## Totals",
         "- Applications this week: **%d** (all-time: %d)" % (len(week_apps), len(apps)),
         "- Responses recorded this week: **%d** (all-time: %d; interviewing/offer now: %d)"
         % (len(week_responses), len(responded), interviews)]
    if week_apps:
        L.append("- This week: " + "; ".join("%s — %s (%s)" % (a["company"], a["role"], a["candidate"])
                                             for a in week_apps))

    L += ["", "## Conversion by lane (all-time)",
          "", "| Lane | Applications | Responses | Days-to-response (avg) |", "|---|---|---|---|"]
    lanes = {}
    for a in apps:
        lanes.setdefault(lane_of(a["role"]), []).append(a)
    for lane, rows in sorted(lanes.items(), key=lambda kv: -len(kv[1])):
        resp = [r for r in rows if r["response"] not in ("—", "-", "")]
        days = [d for d in (response_days(r) for r in resp) if d is not None]
        L.append("| %s | %d | %d | %s |" % (lane, len(rows), len(resp),
                                            ("%.1f" % (sum(days) / len(days))) if days else "—"))

    L += ["", "## ATS coverage vs outcome",
          "", "| Company | Candidate | ATS % | Response |", "|---|---|---|---|"]
    scored = 0
    for a in apps:
        pct = ats.get(norm(a["company"].split("(")[0]))
        if pct is None:
            for k, v in ats.items():
                nk = norm(a["company"].split("(")[0])
                if nk and (k in nk or nk in k):
                    pct = v
                    break
        if pct is not None:
            scored += 1
            L.append("| %s | %s | %d%% | %s |" % (a["company"], a["candidate"], pct,
                                                  a["response"] if a["response"] not in ("—", "-", "") else "— none yet"))
    if not scored:
        L.append("| _(no applications with a scored resume yet)_ | | | |")

    L += ["", "## Follow-ups needed (applied > 14 days, no response)", ""]
    stale = [a for a in apps
             if a["response"] in ("—", "-", "") and re.match(r"^\d{4}-\d{2}-\d{2}$", a["date"])
             and (ref - datetime.date.fromisoformat(a["date"])).days > 14
             and a["status"] not in ("Rejected",)]
    if stale:
        for a in stale:
            L.append("- %s — %s (%s, applied %s, %d days): LinkedIn follow-up to recruiter/hiring manager."
                     % (a["company"], a["role"], a["candidate"], a["date"],
                        (ref - datetime.date.fromisoformat(a["date"])).days))
    else:
        L.append("- none")

    L += ["", "## Active leads overdue for re-verification", ""]
    od = overdue_leads(ref)
    L += ["- " + o for o in od] or ["- none"]
    L += ["", "## Proposed config changes", "",
          "_(Claude fills this in during the Friday review: repeated gaps worth promoting to learning",
          "targets, lanes to emphasize or drop based on the conversion table above. You apply",
          "accepted proposals in the dashboard's ⚙️ Search Config tab.)_", ""]

    os.makedirs(OUTDIR, exist_ok=True)
    out = os.path.join(OUTDIR, "weekly_stats_%s.md" % tag)
    open(out, "w", encoding="utf-8").write("\n".join(L))
    print("wrote", os.path.relpath(out, ROOT))
    print("  %d apps this week / %d all-time; %d responses all-time; %d follow-ups; %d overdue leads"
          % (len(week_apps), len(apps), len(responded), len(stale), len(od)))


if __name__ == "__main__":
    main()
