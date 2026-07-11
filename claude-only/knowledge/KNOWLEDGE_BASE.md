# Knowledge Base — Schema & Workflows

Last updated: (setup)

This directory is the **compiled knowledge layer** for the Job Scout automation, built on the
pattern in [karpathy's LLM wiki](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f).
Its purpose is to **cut tokens and time on every run**: instead of re-reading the append-only logs,
the `logs/archive/` history, and dozens of dated run files to re-derive what we already know, the
agent reads these short, current, cross-linked pages first and only drills into raw sources when a
page points it there. It complements `scripts/archive_logs.py`: archival keeps the *active* logs
small; this dir keeps the *lessons* from the archived history available without re-reading it.

Catalog: [[index]]. Change history: [[log]].

## The three layers

1. **Raw sources (immutable history)** — `job_runs/`, `logs/requirements_signal_log.md`,
   `logs/stale_and_excluded_links.md`, `logs/consolidation_log.md`, `logs/archive/` (rows and
   weeks rotated out by `scripts/archive_logs.py`), `weekly_analysis/`.
   These are append-only truth. The knowledge base **never replaces** them; it distills them.
2. **The wiki (this dir)** — short compiled pages the agent owns and keeps current.
3. **The schema (this file)** — conventions + the ingest/query/lint workflows below.

## What lives here

| Page | Replaces re-deriving from… |
|---|---|
| [[index]] | — (catalog of this dir) |
| [[log]] | — (chronological record of KB updates) |
| [[companies]] | scanning `job_runs/` + pipeline + stale log to recall a company's ATS, quirks, status, lane |
| [[requirements-synthesis]] | re-tallying `requirements_signal_log.md` + its rotated weeks in `logs/archive/` every week |
| [[verification-and-eligibility]] | rediscovering the same ATS-shell + state-eligibility + ITAR gotchas each run |
| [[conversion-learnings]] | re-reading the application log + weekly analyses to recall what converts |
| `candidates/<name>` | re-reading `candidate_profiles.md` for the operational essentials |

## Conventions

- **Short and current.** Each page is a living digest, not an archive. When a fact changes, edit the
  page in place; the raw log keeps the history. If a page grows past ~150 lines, split it.
- **Link with `[[wikilinks]]`.** Cross-reference other KB pages by basename (e.g. `[[companies]]`,
  `[[alex]]`) so Foam draws graph edges and backlinks. Every page should link back to [[index]] and to
  its siblings — keep the graph connected, not star-shaped. Reference a **raw source** by plain path
  (`logs/requirements_signal_log.md`), never a wikilink — it stays out of the graph on purpose.
- **Cite the source of truth.** A compiled claim should say where it came from so it can be re-checked
  (e.g. "per W22 weekly analysis", "6 leads in `requirements_signal_log.md`").
- **The raw logs still win on conflicts.** If a KB page disagrees with the pipeline/application log or
  a rendered-Chrome re-verification, the live source wins — fix the KB page.
- **A company graduates to its own page** (`companies/<slug>.md`) only when its notes get rich enough
  that the register row can't hold them (e.g. an active interview relationship). Until then it stays a
  row in [[companies]].

## Workflows

### Ingest (end of every run — folds into the existing "Persist" step)
After you've written the run file and updated the raw logs, spend a few tokens keeping the KB current:
1. **[[companies]]** — add/refresh a row for every company touched this run (ATS, status, quirk, lane).
   Move newly-dead companies into the register's *Dead / excluded digest*.
2. **[[requirements-synthesis]]** — if a requirement crossed a repeat threshold or a learning target
   changed status, update the per-candidate synthesis (don't re-list every row — update the rollup).
3. **[[conversion-learnings]]** — if a company responded (interview/reject/recruiter contact), record the
   outcome and any pattern it implies.
4. **candidate digests** — only when positioning actually shifts (new strong lane, comp change, gap closed).
5. **[[log]]** — append one dated line: `## [YYYY-MM-DD] ingest | <what changed>`.

Ingest is **hook-enforced**: `scripts/hooks/stop_validate.py` blocks the session end if today's run
file exists but [[log]] has no `ingest` line dated today (same mechanism that enforces the raw log writes).

### Query (answering a question / starting a run)
Read [[index]] → open the relevant compiled page(s) → drill into the raw source only if the page tells you
to. File a genuinely reusable answer back as a new/updated page instead of losing it to chat.

### Lint (Fridays, with the weekly review, or on request)
Health-check the KB: contradictions between a page and the live logs; stale companies still marked active
past their Re-Verify By; requirements the synthesis missed; orphan/duplicate entries; a company whose
notes are now rich enough to graduate to its own page. Fix what you find and log a `lint` line in [[log]].
