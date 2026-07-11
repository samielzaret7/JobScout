#!/usr/bin/env python3
"""
writeback.py - export USER status changes from jobscout.db back to the markdown logs.

Closes the loop that sync.py leaves open: sync.py only flows markdown -> DB, so a
status set in the Streamlit dashboard (status_source='user') was invisible to the
agents, which read the markdown. Run this after any dashboard session (the agents'
SessionStart hook also runs it):

    python scripts/writeback.py            # apply changes
    python scripts/writeback.py --dry-run  # show what would change

What it does, idempotently:
  * DB Applied/Interviewing  -> row appended to logs/job_application_log.md (if the
    link/company+role is not already there) AND pipeline Status cell -> "Applied".
    The Resume File column is auto-filled from resumes/generated/ when a matching
    tailored resume exists.
  * DB Rejected/Interviewing -> application-log Status + Response columns updated
    ("Rejected YYYY-MM-DD (N days)") when the Response cell is still empty.
  * DB Not Interested / Archived -> pipeline Status cell -> "User Skipped".
  * DB No Longer Available   -> pipeline Status cell -> "Expired".
  * Dashboard notes          -> synced into the pipeline row's User Notes as a
    "[user: ...]" fragment (replaced on change, capped at 200 chars).
  * Pending Apply rows whose Re-Verify By date is >2 days past are auto-demoted to
    "Hold — Verify" so a stale lead can't be applied/tailored without a re-check.
  * Resume files: the matching tailored resume + cover letter (+ JD) move between
    resumes/generated/<Candidate>/{active,applied,archived}/ based on the status.
    Matching is candidate + EXACT company token; when the candidate has several
    roles at the same company, role keywords in the filename disambiguate, and
    role-less shared files (e.g. the JD) move only when every role at that company
    lands in the same folder.
  * Afterwards (not in --dry-run): runs scripts/archive_logs.py (prunes resolved
    rows + rotates old signal weeks), regenerates context/search_config.md +
    context/known_leads_index.md from the DB, and runs scripts/refresh.py.
Already-consistent rows are skipped. Nothing in the DB is modified.
"""
import datetime
import os
import re
import shutil
import sqlite3

import jsconfig
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "jobscout.db")
PIPELINE = os.path.join(ROOT, "logs", "job_pipeline_log.md")
APPLOG = os.path.join(ROOT, "logs", "job_application_log.md")
GENERATED = os.path.join(ROOT, "resumes", "generated")
TODAY = datetime.date.today().isoformat()

PIPELINE_STATUS = {
    "Applied": "Applied", "Interviewing": "Applied", "Rejected": "Applied",
    "Not Interested": "User Skipped", "Archived": "User Skipped",
    "No Longer Available": "Expired",
}
APPLOG_STATUSES = ("Applied", "Interviewing", "Rejected")

# Which resume sub-folder a DB status files the resume under.
RESUME_STATE = {
    "Applied": "applied", "Interviewing": "applied", "Rejected": "applied",
    "Not Interested": "archived", "Archived": "archived",
    "No Longer Available": "archived", "Duplicate": "archived",
}
RESUME_FOLDER_STATES = ("active", "applied", "archived")

# filename tokens that carry no role information
GENERIC_TOKENS = {"jd", "cover", "letter", "resume", "cv", "1page", "one", "page", "final"}


def norm(s):
    return re.sub(r"\W+", "", (s or "").lower())


def norm_company(company):
    return norm((company or "").split("(")[0])  # drop parenthetical aliases


def candidate_folder(candidate):
    """Map a DB candidate value ('Alex', 'Alex Doe', ...) to its resume folder."""
    first = (candidate or "").strip().split()[0] if (candidate or "").strip() else ""
    return first if first in jsconfig.FIRSTS else None


def file_tokens(filename):
    """(company_token, role_tokens) a generated filename carries.
    E.g. Alex_Doe_Acme_QA_Automation_Engineer.docx
         -> ('torc', ['systems','engineer','i','test','automation'])"""
    stem = re.sub(r"\.(docx|pdf|txt)$", "", filename)
    for pre in jsconfig.file_prefixes():
        if stem.startswith(pre):
            parts = [p for p in stem[len(pre):].split("_") if p]
            if not parts:
                return "", []
            company_tok = norm(parts[0])
            role_toks = [norm(p) for p in parts[1:]
                         if norm(p) and norm(p) not in GENERIC_TOKENS]
            return company_tok, role_toks
    return "", []


def role_score(role_toks, role_title):
    """How strongly a filename's role tokens point at a given role title."""
    words = {norm(w) for w in re.split(r"\W+", role_title or "") if norm(w)}
    nrole = norm(role_title)
    score = 0
    for t in role_toks:
        if t in words:
            score += 1
        elif len(t) >= 6 and t in nrole:
            score += 1
    return score


class MoveContext:
    """Per-candidate knowledge from the DB used to disambiguate file moves."""

    def __init__(self, rows):
        # rows: every DB job row (candidate, company, role, status)
        self.by_candidate = {}
        for r in rows:
            folder = candidate_folder(r["candidate"])
            if folder:
                self.by_candidate.setdefault(folder, []).append(r)

    def companies(self, folder):
        return {r["company"] for r in self.by_candidate.get(folder, [])}

    def roles_at(self, folder, company):
        nc = norm_company(company)
        return [r for r in self.by_candidate.get(folder, [])
                if norm_company(r["company"]) == nc]


def company_matches(file_tok, row_company, known_companies):
    """True only when the filename's company token unambiguously means row_company.
    Exact normalized match wins; a substring match counts only when it matches no
    OTHER known company for this candidate (prevents Relay ⊂ Relay Robotics)."""
    want = norm_company(row_company)
    if not file_tok or not want:
        return False
    if file_tok == want:
        return True
    known = {norm_company(c) for c in known_companies} | {want}
    if file_tok in known:                      # exact name of a DIFFERENT company
        return False
    if len(file_tok) < 4:
        return False
    hits = {k for k in known if file_tok in k or k in file_tok}
    return hits == {want}


def move_resume_files(row, target_state, dry, ctx):
    """Move generated files for this DB row into target_state.
    Returns a list of (filename, 'folder/from -> to') moved."""
    folder = candidate_folder(row["candidate"])
    if not folder or target_state not in RESUME_FOLDER_STATES:
        return []
    known = ctx.companies(folder)
    same_company = ctx.roles_at(folder, row["company"])
    distinct_roles = {norm(r["role"]) for r in same_company if r["role"]}
    multi_role = len(distinct_roles) > 1
    # where every role at this company wants its files (for role-less shared files)
    company_targets = {RESUME_STATE.get(r["status"]) for r in same_company} if same_company \
        else {target_state}

    moved = []
    for state in RESUME_FOLDER_STATES:
        if state == target_state:
            continue
        src_dir = os.path.join(GENERATED, folder, state)
        if not os.path.isdir(src_dir):
            continue
        for fn in sorted(os.listdir(src_dir)):
            if not os.path.isfile(os.path.join(src_dir, fn)):
                continue
            ctok, role_toks = file_tokens(fn)
            if not company_matches(ctok, row["company"], known):
                continue
            if multi_role:
                if not role_toks:
                    # shared file (e.g. the JD): move only when all roles agree
                    if company_targets != {target_state}:
                        continue
                else:
                    mine = role_score(role_toks, row["role"])
                    others = max((role_score(role_toks, r["role"]) for r in same_company
                                  if norm(r["role"]) != norm(row["role"])), default=-1)
                    if mine <= others:  # not clearly this row's file
                        continue
            moved.append((fn, "%s/%s -> %s" % (folder, state, target_state)))
            if not dry:
                dst_dir = os.path.join(GENERATED, folder, target_state)
                os.makedirs(dst_dir, exist_ok=True)
                shutil.move(os.path.join(src_dir, fn), os.path.join(dst_dir, fn))
    return moved


def find_resume_file(row, ctx):
    """Best generated .docx for this row (for the app log's Resume File column)."""
    folder = candidate_folder(row["candidate"])
    if not folder:
        return None
    known = ctx.companies(folder)
    same_company = ctx.roles_at(folder, row["company"])
    best = None
    for state in RESUME_FOLDER_STATES:
        d = os.path.join(GENERATED, folder, state)
        if not os.path.isdir(d):
            continue
        for fn in sorted(os.listdir(d)):
            if not fn.lower().endswith(".docx") or "cover" in fn.lower():
                continue
            ctok, role_toks = file_tokens(fn)
            if not company_matches(ctok, row["company"], known):
                continue
            mine = role_score(role_toks, row["role"])
            others = max((role_score(role_toks, r["role"]) for r in same_company
                          if norm(r["role"]) != norm(row["role"])), default=0)
            if role_toks and mine < others:
                continue
            cand = (mine, "generated/%s/%s/%s" % (folder, state, fn))
            if best is None or cand[0] > best[0]:
                best = cand
    return best[1] if best else None


# ---------------- DB reads (read-only) ----------------

def _db_rows(sql):
    con = sqlite3.connect("file:%s?mode=ro" % DB.replace("\\", "/"), uri=True)
    con.row_factory = sqlite3.Row
    rows = [dict(r) for r in con.execute(sql).fetchall()]
    con.close()
    return rows


def user_rows():
    return [
        {"candidate": r["candidate"], "company": r["company"], "role": r["role_title"],
         "url": r["source_url"], "status": r["status"], "date": (r["status_changed_at"] or "")[:10]}
        for r in _db_rows("SELECT candidate, company, role_title, source_url, status, "
                          "status_changed_at FROM jobs WHERE status_source='user'")]


def all_rows():
    return [
        {"candidate": r["candidate"], "company": r["company"], "role": r["role_title"],
         "status": r["status"]}
        for r in _db_rows("SELECT candidate, company, role_title, status FROM jobs")]


def notes_rows():
    return [
        {"candidate": r["candidate"], "company": r["company"], "role": r["role_title"],
         "url": r["source_url"], "notes": r["notes"].strip()}
        for r in _db_rows("SELECT candidate, company, role_title, source_url, notes "
                          "FROM jobs WHERE TRIM(COALESCE(notes,'')) != ''")]


# ---------------- pipeline log edits ----------------

def _pipeline_cells(line):
    if not line.lstrip().startswith("|") or "---" in line:
        return None
    cells = line.strip().strip("|").split("|")
    return cells if len(cells) == 11 else None  # Date|Run Source|Company|Role|Location|Link|Tier|Score|Status|Notes|Re-Verify


def update_pipeline(text, row):
    """Set the Status cell of the pipeline line matching the row's URL. Returns (text, changed?)."""
    want = PIPELINE_STATUS.get(row["status"])
    if not want or not row["url"] or row["url"] == "—":
        return text, False
    out, changed = [], False
    for line in text.splitlines(keepends=True):
        cells = _pipeline_cells(line) if row["url"] in line else None
        if cells:
            cur = cells[8].strip()
            if cur != want:
                cells[8] = " %s " % want
                cells[9] = " [dashboard %s: was %s] %s" % (TODAY, cur, cells[9].strip())
                if want in ("Applied", "Expired", "User Skipped"):
                    cells[10] = " — "
                line = "|" + "|".join(cells) + "|\n"
                changed = True
        out.append(line)
    return "".join(out), changed


def sync_user_notes(text, nrows):
    """Mirror dashboard notes into the pipeline as a [user: ...] fragment (replace on change)."""
    out, n = [], 0
    by_url = {r["url"]: r["notes"] for r in nrows if r["url"] and r["url"] != "—"}
    for line in text.splitlines(keepends=True):
        cells = None
        for url, note in by_url.items():
            if url in line:
                cells = _pipeline_cells(line)
                break
        if cells:
            frag = "[user: %s]" % note[:200].replace("|", "/").replace("\n", " ")
            notes_cell = cells[9].strip()
            cleaned = re.sub(r"\[user:[^\]]*\]\s*", "", notes_cell).strip()
            new_cell = ("%s %s" % (frag, cleaned)).strip()
            if new_cell != notes_cell:
                cells[9] = " %s " % new_cell
                line = "|" + "|".join(cells) + "|\n"
                n += 1
        out.append(line)
    return "".join(out), n


def demote_overdue(text):
    """Pending Apply rows >2 days past Re-Verify By become Hold — Verify."""
    limit = (datetime.date.today() - datetime.timedelta(days=2)).isoformat()
    out, n = [], 0
    for line in text.splitlines(keepends=True):
        cells = _pipeline_cells(line)
        if cells and cells[8].strip() == "Pending Apply":
            reverify = cells[10].strip()
            if re.match(r"^\d{4}-\d{2}-\d{2}$", reverify) and reverify < limit:
                cells[8] = " Hold — Verify "
                cells[9] = " [auto-demoted %s: re-verify was due %s] %s" % (TODAY, reverify, cells[9].strip())
                line = "|" + "|".join(cells) + "|\n"
                n += 1
        out.append(line)
    return "".join(out), n


# ---------------- application log edits ----------------

APPLOG_COLS = 9  # Date Applied|Candidate|Company|Role|Link|Status|Resume File|Response|Notes


def _applog_cells(line):
    if not line.lstrip().startswith("|"):
        return None
    cells = line.strip().strip("|").split("|")
    if len(cells) != APPLOG_COLS or set(cells[0].strip()) <= set("-: ") or cells[0].strip() == "Date Applied":
        return None
    return cells


def _row_matches(cells, row):
    if row["url"] and row["url"] != "—" and row["url"] in cells[4]:
        return True
    c, r = norm(cells[2]), norm(cells[3])
    wc, wr = norm(row["company"]), norm(row["role"])
    c_ok = bool(wc) and (c == wc or wc in c or c in wc)
    r_ok = bool(wr) and (r == wr or wr in r or r in wr)
    return c_ok and r_ok


def applog_has(text, row):
    return any(_row_matches(c, row) for c in
               (_applog_cells(ln) for ln in text.splitlines()) if c)


def applog_append(text, row, resume_file):
    """Insert a 9-column row right under the header separator (newest first)."""
    status = "Interviewing" if row["status"] == "Interviewing" else \
             ("Rejected" if row["status"] == "Rejected" else "Applied")
    response = "—" if status == "Applied" else (row["status"] + " (date TBD)")
    new = ("| %s | %s | %s | %s | %s | %s | %s | %s | status set via dashboard %s |"
           % (row["date"] or TODAY, row["candidate"], row["company"], row["role"],
              row["url"] or "—", status, resume_file or "Not logged", response, TODAY))
    lines = text.splitlines()
    for i, ln in enumerate(lines):
        if ln.startswith("|") and set(ln.replace("|", "").strip()) <= set("-: "):
            lines.insert(i + 1, new)
            break
    return "\n".join(lines) + ("\n" if text.endswith("\n") else "")


def backfill_resume_files(text, ctx):
    """Fill 'Not logged' Resume File cells from resumes/generated/ (the weekly
    review needs this column to correlate tailoring with outcomes)."""
    out, n = [], 0
    for line in text.splitlines(keepends=True):
        cells = _applog_cells(line)
        if cells and cells[6].strip() == "Not logged":
            row = {"candidate": cells[1].strip(), "company": cells[2].strip(),
                   "role": cells[3].strip()}
            found = find_resume_file(row, ctx)
            if found:
                cells[6] = " %s " % found
                line = "|" + "|".join(cells) + "|\n"
                n += 1
        out.append(line)
    return "".join(out), n


def update_applog_response(text, row):
    """Fill Status + Response for Rejected/Interviewing outcomes reported via the dashboard."""
    if row["status"] not in ("Rejected", "Interviewing"):
        return text, False
    word = "Rejected" if row["status"] == "Rejected" else "Interview"
    out, changed = [], False
    for line in text.splitlines(keepends=True):
        cells = _applog_cells(line)
        if cells and _row_matches(cells, row):
            resp = cells[7].strip()
            if resp in ("—", "-", "") or resp.endswith("(date TBD)"):
                when = row["date"] or TODAY
                days = ""
                if re.match(r"^\d{4}-\d{2}-\d{2}$", cells[0].strip()):
                    try:
                        applied = datetime.date.fromisoformat(cells[0].strip())
                        days = " (%d days)" % (datetime.date.fromisoformat(when) - applied).days
                    except ValueError:
                        pass
                cells[7] = " %s %s%s " % (word, when, days)
                cells[5] = " %s " % row["status"]
                line = "|" + "|".join(cells) + "|\n"
                changed = True
        out.append(line)
    return "".join(out), changed


# ---------------- post-writeback derived work ----------------

def run_followups():
    """Archive resolved log rows, regenerate context files, rebuild views. No AI."""
    subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "archive_logs.py")], check=False)
    try:
        sys.path.insert(0, os.path.join(ROOT, "dashboard"))
        import db as jsdb  # noqa: E402
        jsdb.init_db()
        jsdb.regenerate_context_files(ROOT)
        print("Regenerated context/search_config.md + context/known_leads_index.md")
    except Exception as e:  # noqa: BLE001 - derived files; never fail the writeback
        print("Context-file regeneration skipped:", e)
    subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "refresh.py")], check=False)


def main():
    dry = "--dry-run" in sys.argv
    pipeline = open(PIPELINE, encoding="utf-8").read()
    applog = open(APPLOG, encoding="utf-8").read()
    ctx = MoveContext(all_rows())
    p_changes = a_changes = r_changes = resp_changes = 0

    for row in user_rows():
        pipeline, ch = update_pipeline(pipeline, row)
        if ch:
            p_changes += 1
            print("[pipeline] %s — %s -> %s" % (row["company"], row["role"], PIPELINE_STATUS[row["status"]]))
        if row["status"] in APPLOG_STATUSES and not applog_has(applog, row):
            resume = find_resume_file(row, ctx)
            applog = applog_append(applog, row, resume)
            a_changes += 1
            print("[app-log ] + %s — %s (%s; resume: %s)" % (row["company"], row["role"],
                                                             row["status"], resume or "not found"))
        applog, ch = update_applog_response(applog, row)
        if ch:
            resp_changes += 1
            print("[response] %s — %s -> %s" % (row["company"], row["role"], row["status"]))
        target = RESUME_STATE.get(row["status"])
        if target:
            for fn, where in move_resume_files(row, target, dry, ctx):
                r_changes += 1
                print("[resume  ] %s  (%s, %s)" % (fn, where, row["company"]))

    applog, n_backfill = backfill_resume_files(applog, ctx)
    if n_backfill:
        a_changes += n_backfill
        print("[app-log ] backfilled Resume File on %d row(s)" % n_backfill)
    pipeline, n_notes = sync_user_notes(pipeline, notes_rows())
    if n_notes:
        print("[notes   ] %d pipeline row(s) updated with [user: ...] notes" % n_notes)
    pipeline, n_demoted = demote_overdue(pipeline)
    if n_demoted:
        print("[demote  ] %d overdue Pending Apply row(s) -> Hold — Verify" % n_demoted)

    if dry:
        print("DRY RUN: %d pipeline, %d app-log update(s), %d response update(s), "
              "%d note sync(s), %d demotion(s), %d resume move(s) — nothing written."
              % (p_changes, a_changes, resp_changes, n_notes, n_demoted, r_changes))
        return
    if p_changes or n_notes or n_demoted:
        open(PIPELINE, "w", encoding="utf-8").write(pipeline)
    if a_changes or resp_changes:
        open(APPLOG, "w", encoding="utf-8").write(applog)
    print("Done: %d pipeline, %d app-log update(s), %d response update(s), "
          "%d note sync(s), %d demotion(s), %d resume move(s)."
          % (p_changes, a_changes, resp_changes, n_notes, n_demoted, r_changes))
    if "--no-followups" not in sys.argv:
        run_followups()


if __name__ == "__main__":
    main()
