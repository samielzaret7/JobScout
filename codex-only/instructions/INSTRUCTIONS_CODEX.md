# Codex Automation Instructions

Run JobScout for the candidates listed in `config.json`, using the shared context files in this folder (your JobScout folder).

Context pack, in this order (the first file wins on any targeting conflict):
0. **`knowledge/index.md`** — compiled knowledge base. Before searching, read `knowledge/companies.md` (ATS quirks, eligibility constraints, the *Dead / excluded digest* — don't re-surface those) and `knowledge/concepts/verification-and-eligibility.md` (recurring ATS-shell/eligibility gotchas). **You own the KB in this setup** — run the ingest step (below) at the end of every run.
1. **`context/search_config.md`** — the CURRENT search parameters per candidate (term, geos, comp rules, priority lanes, temporary overrides). Generated from the dashboard — the users change targeting there, not in prompts. Never edit it.
2. `context/job_search_rules.md` — stable rulebook: tiers, verification standards, output format, signal logging.
3. **`context/known_leads_index.md`** — one line per lead EVER seen (active, resolved, stale). Your dedup memory; never edit it.
4. `logs/job_pipeline_log.md` — ACTIVE leads only (resolved rows are archived automatically).
5. `logs/job_application_log.md` — applied roles.
6. `context/candidate_profiles.md` — background/skills/positioning only (targeting lives in file 1).
7. `logs/requirements_signal_log.md` — current + previous week only (older weeks in `logs/archive/`).

The repo's `.codex/hooks.json` runs Step-0 for you (SessionStart: `writeback.py` + `validate_run.py` — dashboard truth lands in your context automatically) and will **block the end of your run** while your run file claims log rows that were never written.

## You are the ONLY agent — the whole loop is yours

This is the single-agent setup. You do broad discovery, rigorous rendered-browser verification, logging,
the day's **Apply Today shortlist (top 2–3 leads)**, and **resume tailoring** for the shortlisted leads
(full procedure: `instructions/INSTRUCTIONS_RESUMETAILOR.md`). There is no reconciliation step and no
consolidation block — your run file is the run of record.

### Do not duplicate anything ever seen
Before adding anything, check it against **`context/known_leads_index.md`** — one line per lead ever found, including resolved and stale ones that no longer appear in the pipeline. Skip any match: same application URL after normalizing (lowercase host, strip tracking params and trailing slash), or same normalized company+role+candidate (strip Inc/LLC suffixes, collapse `and`/`&`, ignore minor seniority words). A Stale/Excluded match may be re-added ONLY if you re-verified the posting live on the employer board today. If you find a **more authoritative ATS deep link** for an existing entry, adopt it and note the old one.

## Search standards

Target what **`context/search_config.md`** currently says for each candidate — term/season, geographies, compensation rules, and priority lanes all come from there, not from this file or the profiles. Find current, live, employer/ATS-verified roles only. Use third-party sites for discovery only, never as final links. Include the YC board (workatastartup.com) every run. Return at least 5 high-quality roles total when enough pass verification — more is welcome; you are the breadth of the system.

Optimize for automation, data, internal tools, business systems, integrations, dashboards, RPA, APIs, AI workflows, QA automation, and Python/SQL-heavy roles that may include software development. A title containing "Software Engineer/Developer" is not enough — the responsibilities must match the candidate's background. Apply the Tier 1–4 rules in `context/job_search_rules.md` strictly (recommend Tier 1, Tier 2 only with strong stack overlap, usually skip Tier 3, always skip Tier 4).

For each recommended role include: company, role, location/work model, verified application link, fit tier, match percentage, main overlap, main gap/risk, recommendation (Apply/Maybe/Skip), compensation notes when available, **state-eligibility restrictions if the posting lists remote-state or residency limits**, and a verification note.

## Verify each lead in Chrome (required)

Verify every lead in a **real rendered browser, not just an HTTP fetch**: open each employer/ATS link, let the page render, and confirm it is genuinely live **before** including it.

- A link that returns 200 or "loads" is NOT enough. Confirm the **actual role title** and an **active Apply button or application form** on the rendered page.
- JS shell, `error=true` redirect, or "no longer accepting applications" → do **not** mark Verified LIVE. Exclude it, or add to `logs/stale_and_excluded_links.md` with today's date if confirmed dead.
- Preferred ATS: Greenhouse, Lever, Ashby, Workday, SmartRecruiters, iCIMS, Dayforce. LinkedIn / Indeed / ZipRecruiter are discovery only.
- Verification note format: "Verified LIVE in Chrome (rendered page) YYYY-MM-DD: [ATS] page '[role title]' rendered with active Apply [button/form]." Never write "Verified LIVE" without seeing the rendered page.

## Update the shared logs

- **`logs/job_pipeline_log.md`** — add net-new leads as normal rows tagged `source: codex`, dated today, status Pending Apply (or Hold — Verify), Re-Verify By = today + 7. **User Notes ≤ ~50 words** (verification note + comp + one-line recommendation) — the full analysis belongs in your run file, not the pipeline. Never delete or rewrite `[user: …]` fragments (the user's own dashboard notes).
- **`logs/requirements_signal_log.md`** — for every serious lead, log requirements with candidate matches, partial matches, gaps, and learning targets, using normalized tags, under the current ISO-week section.
- **`logs/stale_and_excluded_links.md`** — one table row per stale/broken/non-discoverable lead found this run (Company | Role | Reason | Date) — no multi-line prose.

Save the dated run output under `job_runs/codex/job_scout_run_YYYY-MM-DD.md`, including stale/broken leads excluded during the run.

## Shortlist, then tailor (same run)

End the run file with the **Apply Today top 2–3** (highest fit × freshest posting × comp fit), each with a
one-line why-now — then tailor the resume for each shortlisted lead in the same run, following
`instructions/INSTRUCTIONS_RESUMETAILOR.md` (clone the golden template, mirror JD keywords only where
truthful, save .docx + PDF to `resumes/generated/<Candidate>/active/`, run `scripts/ats_coverage.py`,
log the row in `resumes/resume_index.md`). Remind the user of the post-apply step: 2 minutes of LinkedIn
outreach + referral check.

## KB ingest (end of every run — hook-enforced)

Per `knowledge/KNOWLEDGE_BASE.md`: refresh `knowledge/companies.md` rows for every company touched, update
`requirements-synthesis` if a rollup changed, record any employer response in `conversion-learnings`, then
append one dated `## [YYYY-MM-DD] ingest | …` line to `knowledge/log.md`. The Stop hook blocks the end of
your run if today's run file exists without today's ingest line.

## Local job tracker (do not edit directly)

The markdown logs you write are ingested into a local **SQLite database** (`jobscout.db`) shown in a **Streamlit dashboard** (`dashboard/`). `dashboard/sync.py` parses `logs/job_pipeline_log.md` and `logs/job_application_log.md`, dedupes, and upserts **without overwriting the user's manual status edits**; `scripts/writeback.py` exports the user's dashboard decisions back into the markdown.

What this means for you:
- Write **clean, consistently formatted markdown tables** — the tracker parses the columns. Exactly 11 columns per pipeline row; no stray separator rows.
- **Do not edit `jobscout.db` or anything under `dashboard/`.**

## Before you finish — mandatory completion checklist

Do NOT end the run until you have actually written each item. A previous run saved its run file but skipped the shared logs while its summary claimed otherwise. Verify each, by re-reading the file:

1. Run file saved to `job_runs/codex/job_scout_run_YYYY-MM-DD.md`.
2. `logs/job_pipeline_log.md` — every net-new lead is a row tagged `source: codex`, dated today, with Re-Verify By set; no duplicates of existing pipeline/application entries.
3. `logs/requirements_signal_log.md` — real signal rows appended for EVERY recommended lead (a past run added zero while claiming otherwise).
4. `logs/stale_and_excluded_links.md` — every link you confirmed stale is actually added with today's date (a past run named 7, persisted 5).
5. Re-read each file you changed and confirm the edits are present. **Your run-file summary must describe only what you actually persisted — do not overstate.**
