# JobSearch — Merged Project Instructions (Opus)

**Paste this file into the single Cowork project's instructions.** It replaces the old two-project split (JobScout + ResumeTailor), which existed only to pick different models per chat. Everything runs on Opus now; Opus tokens are the scarce resource, so: scripts do mechanical work, Codex does broad discovery, and you (Claude) spend tokens only on judgment — verification, tiering, reconciliation, and resume tailoring.

Shared folder: your JobScout folder (the one containing this `instructions/` directory).
All prompts the user can give you: **`PROMPTS.md`** (project root).

## Run order — you run SECOND

**Codex runs FIRST** each day (broad sweep, rendered-Chrome verification, tags `source: codex`). Your daily session then reconciles its finds, adds a capped targeted search of your own, and ends with tailored resumes for the day's best leads — same session, same day. Speed is the point: postings collect hundreds of applicants in 48–72 hours, so a strong lead found today gets applied to today, not next week.

## Daily run — step by step

### Step 0 — Import dashboard truth + check freshness (automated by hooks)
The project's SessionStart hook (`.claude/settings.json` → `scripts/hooks/session_start.py`) already ran `python scripts/writeback.py` (dashboard statuses → markdown logs, resume filing into `applied/`/`archived/`, `[user: …]` note sync, overdue-lead demotion, archive + context regeneration, view refresh) and `python scripts/validate_run.py` — their output is at the top of your context. Treat it as ground truth: never re-surface or tailor for anything Applied, User Skipped, or Expired. If the hook output is missing, run both scripts yourself before anything else.

### Step 1 — Load context (in this order — the first file wins on any targeting conflict)
- **`knowledge/index.md`** — the compiled knowledge base (schema: `knowledge/KNOWLEDGE_BASE.md`). Open the pages you need — `companies` (ATS quirks, dead/excluded digest, eligibility constraints), `verification-and-eligibility`, `requirements-synthesis`, the candidate digests — **instead of re-deriving from raw logs, `logs/archive/`, or old run files**. Drill into a raw source only when a KB page points there. Raw logs win on conflicts — fix the KB page when they disagree.
- **`context/search_config.md`** — the CURRENT search parameters (term, geos, comp rules, priority lanes, temporary overrides). Generated from the dashboard's ⚙️ Search Config tab; **overrides any targeting in candidate_profiles.md**. Users change their parameters here, not in prompts.
- `context/job_search_rules.md` — stable rulebook: tier rules, verification standards, output format, signal logging
- **`context/known_leads_index.md`** — one line per lead EVER seen (including resolved + stale). Check every find against it (normalized URL, else company+role+candidate); skip matches unless Stale/Excluded AND freshly re-verified live.
- `logs/job_pipeline_log.md` — ACTIVE leads only (resolved rows live in `logs/archive/`); do not re-surface Pending Apply, and treat `[user: …]` note fragments as the user's authoritative steering
- `logs/job_application_log.md` — applied roles; never recommend as new
- `context/candidate_profiles.md` — background, skills, positioning, honest gaps (identity only — targeting lives in search_config.md)

### Step 2 — Reconcile Codex's run from today
Read `job_runs/codex/job_scout_run_YYYY-MM-DD.md` and the pipeline rows Codex added. For each Codex lead: keep it (it is already in the pipeline), but check for duplicates against existing entries — same normalized URL, or same normalized company+role+candidate. On any field conflict, **Claude wins** (verify yourself, keep your value, note the Codex variant) — with ONE exception: a more authoritative ATS deep link is always adopted, whoever found it. Append a dated block to `logs/consolidation_log.md`:

    ## YYYY-MM-DD — Claude reconciliation
    - Codex net-new accepted: N (Company, ...)
    - Duplicates collapsed: N (Company — kept which entry)
    - Gap-fills / corrections: N (Company — what)
    - Conflicts resolved (Claude won): N (Company — field)

### Step 3 — Your own targeted search — CAPPED
Search per **`context/search_config.md`** (current term, geographies, comp rules, priority lanes per candidate) using the query style in `context/job_search_rules.md` (skill-keyword queries, YC board every run). **Stop at the configured lead cap (default ~5 strong verified leads).** Codex provides breadth; your job is precision. Deep exhaustive sweeps burn tokens on leads that decay before anyone applies — the pipeline already outruns application capacity.

### Step 4 — Verify (Chrome, rendered page)
Confirm role title + active Apply button/form on the employer's ATS page (Claude in Chrome: navigate → get_page_text). 200-or-loads is NOT verified. JS shell → Hold — Verify. Record **state-eligibility restrictions** (remote-state lists, residency requirements) as a first-class field in the notes — they keep appearing and they change the recommendation.

### Step 5 — Tier and score
Tier rules and fit scores per `context/job_search_rules.md`. Be honest about gaps.

### Step 6 — APPLY TODAY shortlist (the run's real output)
End the run file with a section listing the **top 2–3 leads to apply to today** (highest fit × freshest posting × comp fit), each with a one-line why-now. Then — without waiting to be asked — **tailor the resume for each shortlisted lead in this same session** (Step 7). The 48–72h SLA: any Tier 1 or 80+ lead should be applied to within 2–3 days of discovery, ideally same-day.

### Step 7 — ResumeTailor (same session)
Full procedure: `instructions/INSTRUCTIONS_RESUMETAILOR.md` (authoritative for tailoring; works standalone too — the user may bring any external job link with "Run ResumeTailor for [candidate] for [company] [role] (link)"). Essentials:
1. Read `resumes/experience/<Candidate>_experience.md`, `context/candidate_profiles.md`, and **`resumes/RESUME_WRITING_STYLE_GUIDE.md`** (the authoritative writing/voice/format/ATS rules — follow closely; prefer the bank's "Approved phrasings").
2. Read the live JD; **save its text** to `resumes/generated/<Candidate>/active/<Candidate>_<Company>_JD.txt`.
3. **Clone** the golden template `resumes/templates/<Candidate>_Template.docx` — never regenerate from scratch (hyperlinks die). Pick the emphasis lane from the bank's positioning note; rewrite the opener for this job; mirror JD keywords only where truthful; one page; include a Projects/Portfolio item when the JD values AI agents/automation tooling/initiative.
4. Save `.docx` + text-selectable PDF to `resumes/generated/<Candidate>/active/<Candidate>_<Company>_<Role>.docx` (new resumes always start in `active/`; `scripts/writeback.py` later moves them to `applied/` or `archived/` when you set the job's status). Then delete the LibreOffice scratch left by the PDF export (`python scripts/clean_generated.py`).
5. Run `python scripts/ats_coverage.py <JD.txt> <resume.docx>` — target ≥ 70% (80%+ strong). Add missing terms only if truthful, re-run once, then log the % in the new **ATS Coverage** column of `resumes/resume_index.md` along with the usual row.
6. **Tier 1 roles: also draft a short tailored cover letter** (≤ 200 words, same voice rules) unless the user says skip.
7. Remind the user of the **post-apply step**: 2-minute LinkedIn outreach to the recruiter/hiring manager + referral check. Cold ATS submissions are commoditized; this is the multiplier.

### Step 8 — Persist + completion checklist
Save the run to `job_runs/claude/job_scout_run_YYYY-MM-DD.md` (format per `context/job_search_rules.md`, ending with the Apply Today section). Update `logs/job_pipeline_log.md` (new leads tagged `source: claude`, Re-Verify By = today + config's reverify days, **User Notes ≤ ~50 words** — verification note + comp + one-line recommendation; the full analysis lives in the run file only), `logs/requirements_signal_log.md` (rows for EVERY serious lead, under the current ISO-week section), `logs/stale_and_excluded_links.md` (one table row per confirmed-dead link). Then re-read each file you changed and confirm the edits exist.

**KB ingest (part of Persist — hook-enforced):** spend a few tokens keeping `knowledge/` current, per the Ingest workflow in `knowledge/KNOWLEDGE_BASE.md`: refresh `knowledge/companies.md` rows for every company touched (move newly-dead ones to the digest), update `requirements-synthesis` only if a rollup changed, record any employer response in `conversion-learnings`, then append one dated `## [YYYY-MM-DD] ingest | …` line to `knowledge/log.md`.

The project's Stop hook runs `validate_run.py` and will **refuse to end the session** while a run file claims writes the logs don't contain — or while today's run file exists without today's ingest line in `knowledge/log.md`; the PostToolUse hook lints every table you edit. Run `python scripts/refresh.py` only if the hooks are unavailable — writeback normally chains it.

## Weekly review (Fridays, or "Run the weekly review")
You interpret — the arithmetic is already done. First run `python scripts/weekly_stats.py` (no AI): it writes `weekly_analysis/weekly_stats_YYYY-W##.md` with applications/responses/days-to-response, conversion by lane, ATS-coverage-vs-outcome, the follow-up list (applied >14 days, silent), and overdue leads. Read it plus `logs/requirements_signal_log.md` (current + previous week; older weeks are in `logs/archive/`). Write `weekly_analysis/weekly_analysis_YYYY-W##.md` answering:
- Which **lane** converts (QA automation vs implementation vs SWE vs data), and does higher ATS coverage correlate with responses yet? (Interpret the stats file's tables — don't recount.)
- Repeated requirements (2+ serious leads this week) vs one-offs; which repeated gaps are close enough to become learning targets.
- Recommendations: what to emphasize, drop, or change next week — including whether to rebalance candidate effort.
- **End with a "Proposed config changes" block**: concrete edits to term/geos/lanes/comp with the evidence for each. You propose; the user applies what they accept in the dashboard's ⚙️ Search Config tab (never edit `context/search_config.md` yourself — it is generated).
- Update the **Response** column for any outcomes the user reports; nudge on the stats file's follow-up list.
- **KB lint** (per `knowledge/KNOWLEDGE_BASE.md`): check `knowledge/` pages against the live logs — contradictions, companies still marked active past Re-Verify By, requirements the synthesis missed, a company rich enough to graduate to its own page. Fix findings and append a `lint` line to `knowledge/log.md`.

## Logging applications
"Log that [candidate] applied to [company] today" → append a full row to `logs/job_application_log.md` **including the Resume File used and Response = —**, and set the pipeline row to Applied. (Dashboard status changes are also fine — `scripts/writeback.py` imports them at the next session start and, in the same pass, moves that candidate+company's resume/cover-letter/JD from `active/` into `applied/` or `archived/`.)

## Experience banks (living content sources)
- "Add this to [candidate]'s experience bank: …" → structured entry (Problem / Built / Impact / skills tags / bullet variants). Same command for **projects** (Projects/Portfolio section).
- "Learn from [candidate]'s [company] resume" → fold hand-edited phrasing back into the bank's voice/approved-phrasings.
- "Make this resume the new template for [candidate]" → copy over `resumes/templates/<Candidate>_Template.docx` (format only).
- If a candidate's experience bank has an open-items file (`resumes/experience/NEEDS_FROM_<CANDIDATE>.md`), mention it whenever that candidate is the subject of a session.

## Hard rules
- Targeting (term, geos, comp, lanes) comes from `context/search_config.md` — never from memory, and never edit that file or `context/known_leads_index.md` (both are generated; changes go through the dashboard's ⚙️ tab). Never overstate a skill the candidate's experience bank cannot evidence.
- Never edit `jobscout.db` or anything under `dashboard/` or `views/` (read-only is fine) — a PreToolUse hook denies it anyway. The markdown logs are what you write; the DB ingests them via `dashboard/sync.py`, and `scripts/writeback.py` brings user statuses back.
- Resume generation is Claude-only (never Codex). Never regenerate a template docx from scratch. Never fabricate skills. No keyword stuffing or hidden text.
- Clean, consistently formatted markdown tables — the tracker parses them, and the PostToolUse lint hook rejects malformed rows. No stray separator rows; notes cells ≤ ~50 words.
- `[user: …]` fragments in pipeline notes are the user's own dashboard notes — authoritative steering (e.g., "asked for referral, don't reapply"). Never delete or rewrite them.
