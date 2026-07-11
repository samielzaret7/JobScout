# Job Scout Tracker — Local Dashboard

A local, browser-based tracker for the scraped job listings. View, filter, and update
application statuses; changes save persistently to a local SQLite database. Built to sit
on top of the existing Claude + Codex scraping automation in this folder.

Run it with:

```
cd dashboard
streamlit run app.py
```

Then open the local URL Streamlit prints (default http://localhost:8501).

---

## 1. Recommended architecture

A simple, local-first, three-layer design:

```
  Scraper (Claude + Codex)         Storage                 UI
  ────────────────────────         ───────                 ──
  logs/job_pipeline_log.md     ─┐
  logs/job_application_log.md  ─┼─►  sync.py  ─►  jobscout.db  ◄─►  app.py (Streamlit)
  (markdown, unchanged)     ┘    (ingest +     (SQLite)         browser dashboard
                                  dedup)
```

- **The scraper keeps writing markdown** (its natural output) — nothing about the automations changes.
- **`sync.py` is the bridge**: it parses the markdown logs, deduplicates, and upserts rows into SQLite. This is the "scraper writes to the database after each run" step. It runs automatically when you open the dashboard, on the **🔄 Sync from scraper** button, and can be run standalone (`python sync.py`).
- **`db.py`** is the only thing that touches the database (schema + reads + writes).
- **`app.py`** is the Streamlit UI. It reads from and writes to the same `jobscout.db`.

Why this shape: the database becomes the **source of truth for the things you manage** (status, notes), while the markdown stays the source of truth for **what was scraped**. The sync is one-directional (markdown → DB) and never overwrites a status or note you edited in the UI, so re-running the scraper can't clobber your work.

---

## 2. Recommended storage format — **SQLite** (your default is correct)

| Option | Verdict | Why |
|---|---|---|
| **SQLite** | ✅ **Use this** | A real database in a single local file — no server. Gives you concurrent-safe writes, indexed filtering/sorting, a unique constraint for deduplication, and a separate history table, all from Python's standard library. Perfect for one user managing hundreds–thousands of rows. |
| CSV | ❌ for the store | Fine as an **export** format (the dashboard exports CSV). As the live store it's fragile: no types, no constraints, easy to corrupt on concurrent writes, and you'd hand-roll dedup and history. |
| JSON | ⚠️ | Good for nested/config data. For tabular rows you must load the whole file, mutate, and rewrite it on every change — risky and slow, and querying/filtering is manual. |
| Markdown | ❌ for the store | Great for human-readable scrape logs (which is exactly what the scraper already produces), but it is not a queryable data store. Parsing it on every status update would be slow and brittle. |

Net: **SQLite for the live store, Markdown stays the scraper's log, CSV is the export.** That's what this build does.

---

## 3. Recommended web framework — **Streamlit** (your default is correct), with the trade-offs

| Option | Verdict | Why / why not |
|---|---|---|
| **Streamlit** | ✅ **Use this** | Python-native, fastest path to a filter-and-edit data app. `st.data_editor` gives an editable grid with a real dropdown column for status; sidebar filters, metric cards, tabs, and CSV download are one-liners. No HTML/JS/CSS or API layer to maintain. Ideal for a single-user local tool. |
| Flask | ⚠️ More work | Maximum control and a clean REST API, but you write the HTML templates, the JS for inline editing, and the routing yourself. Worth it only if this becomes a multi-user web service. |
| FastAPI | ⚠️ Backend-only | Excellent for a typed JSON API (and a good future step if a phone app or the scraper should write over HTTP), but it is **not** a UI — you'd still pair it with a separate frontend. |
| Gradio | ⚠️ | Brilliant for ML input/output demos; weaker for dense, editable, filterable tables like a job tracker. |
| NiceGUI | ⚠️ Strong alternative | Lovely component model and more layout control than Streamlit; smaller ecosystem and a steeper learning curve. A reasonable pick if you outgrow Streamlit's layout limits. |
| Panel / Dash | ⚠️ | Powerful for analytical dashboards and large datasets; heavier and more verbose than needed here. |

Net: **Streamlit** gives the best value for "filter + edit tabular data locally." The page here is **not just a table** — it has a metrics header, a full filter sidebar, an editable grid tab, and a friendlier **card view** tab with per-job status dropdowns, notes, quick "Applied/Archive" buttons, and a status-history expander.

If you later want the scraper or a phone to update jobs over the network, add a small **FastAPI** service in front of `db.py` — the data layer is already cleanly separated, so the UI wouldn't change.

---

## 4. Folder structure

```
JobScoutAutomation/
├─ jobscout.db                 # SQLite database (created/updated on sync)
├─ logs/
│   ├─ job_pipeline_log.md     # scraper output — read by sync
│   └─ job_application_log.md  # scraper output — read by sync
└─ dashboard/
   ├─ app.py                   # Streamlit UI  ← `streamlit run app.py`
   ├─ db.py                    # SQLite schema + all reads/writes + dedup helpers
   ├─ sync.py                  # markdown → SQLite ingest (the scraper→DB step)
   ├─ requirements.txt         # streamlit, pandas
   ├─ run_dashboard.bat        # double-click launcher (Windows)
   └─ README_DASHBOARD.md      # this file
```

The database lives at the project root so the whole system (scraper + dashboard) shares one store.

---

## 5. Database schema

`jobs` — one row per unique job:

| Column | Type | Notes |
|---|---|---|
| id | INTEGER PK | |
| dedup_key | TEXT UNIQUE | primary dedup key: normalized URL, else company+role+candidate |
| cr_key | TEXT | secondary dedup key: company+role+candidate (catches the same role under two links) |
| candidate | TEXT | candidate first names (from `config.json`) |
| company | TEXT | |
| role_title | TEXT | |
| location | TEXT | |
| work_mode | TEXT | Remote / Hybrid / On-site / Unknown (derived) |
| platform | TEXT | Greenhouse / Lever / Ashby / … (derived from URL) |
| source_url | TEXT | the verified application link |
| fit_tier | TEXT | from the scraper |
| match_score | INTEGER | the scraper's fit score |
| status | TEXT | New / Applied / Interviewing / Rejected / Offer / Not Interested / Duplicate / Archived |
| status_source | TEXT | `scraper` or `user` — protects your edits from being overwritten |
| notes | TEXT | **your** notes (never touched by sync) |
| scrape_note | TEXT | the scraper's verification/context text (read-only) |
| date_extracted | TEXT | the date the job was first found (YYYY-MM-DD) |
| source_model | TEXT | claude / codex / both |
| run_source | TEXT | which run file it came from |
| archived | INTEGER | 0/1 — hide from the default view |
| first_found_at | TEXT | when first added |
| last_seen_at | TEXT | last time the scraper re-surfaced it |
| last_updated_at | TEXT | last edit (scraper or you) |
| status_changed_at | TEXT | when the status last changed |

`status_history` — full audit trail (one row per status change):

| Column | Type |
|---|---|
| id | INTEGER PK |
| job_id | INTEGER → jobs.id |
| old_status | TEXT |
| new_status | TEXT |
| changed_at | TEXT |
| note | TEXT |

Statuses supported: **New, Applied, Interviewing, Rejected, Offer, Not Interested, Duplicate, Archived.**

---

## 6. Deduplication (matches the automations' system)

The automations already dedupe by **(1) application URL, then (2) company + role + candidate.** The database mirrors that:

- `dedup_key` = normalized URL when present (lowercased host, query/fragment/trailing-slash stripped), else the company+role+candidate key.
- `cr_key` = company + role + candidate, with parentheticals/suffixes stripped and the candidate normalized to a first name (so "Alex" and "Alex Doe" match, and "Acme (Holdings)" matches "Acme (Holdings LLC)").
- On ingest, a job matches an existing row by **`dedup_key` OR `cr_key`**, so the same role found under two different links (e.g., a careers-page URL in the pipeline vs. a Greenhouse deep link in the application log) collapses to **one** row — and the more authoritative ATS link is kept.

In the seed data this merged 50 markdown rows into **45 unique jobs**.

---

## 7. Implementation plan (what was built)

1. **`db.py`** — schema creation, connection, dedup/derivation helpers, `upsert_job` (preserves user edits), `update_status` / `update_notes` / `set_archived` (each records history), a pandas loader, and a metrics query.
2. **`sync.py`** — parses `logs/job_pipeline_log.md` (active leads + Codex net-new) and `logs/job_application_log.md` (authoritative applied/rejected statuses), maps markdown statuses to the tracker's statuses, dedupes, and upserts.
3. **`app.py`** — the Streamlit dashboard (filters, metrics, editable grid, card view, export, persistence).
4. Tested end-to-end on the real markdown: 45 unique jobs ingested, dedup verified, a status edit persisted with a history row.

---

## 8. Run it locally

```
# one time
cd dashboard
pip install -r requirements.txt        # add --break-system-packages on some Linux setups

# every time
streamlit run app.py
```

Or just double-click **`run_dashboard.bat`**.

On launch the app creates `jobscout.db` (if needed), syncs the latest jobs from the markdown logs, and opens in your browser. Filter today's jobs (or the latest day), review them, change a status from the dropdown, add notes, mark applied, archive, and export — every change is saved to `jobscout.db` immediately.

**After each scrape**, refresh the data either by clicking **🔄 Sync from scraper** in the dashboard, or by running `python sync.py` (or wire that into your daily routine). The dashboard also auto-syncs every time you open it.

---

## 9. Future improvements

- **FastAPI service** in front of `db.py` so the scraper (or a phone) can POST new jobs over HTTP instead of via markdown.
- **Have the agents write straight to SQLite** (call `sync.py` at the end of each Claude/Codex run) so the DB is always current without opening the dashboard.
- **Charts**: applications-per-week, funnel (New → Applied → Interviewing → Offer), response-rate by platform.
- **Reminders**: flag "Applied >14 days, no response" for follow-up; surface re-verify-by dates.
- **Resume linkage**: join to the `resumes/generated/` files so each job shows which tailored resume was sent.
- **Bulk actions** in the grid (multi-select → set status / archive).
- **Auth + hosting** only if you ever want it off your machine (Streamlit Community Cloud, or the FastAPI service behind a login).
- **Stale-link recheck**: a background job that re-verifies `source_url`s and auto-sets status to Archived when a posting 404s.
