# JobScout — Integrated version (Codex + Claude)

Two agents, one shared folder: **Codex runs first** each day (broad discovery + rendered-browser
verification), **Claude runs second** (reconciles Codex's finds, adds a capped precision search, picks the
Apply-Today shortlist, and tailors those resumes). Claude wins on conflicts; resumes are Claude-only.

## How it works (all versions)

- **Daily loop:** the agent searches per your `context/search_config.md`, verifies every lead on a real
  rendered ATS page, tiers it honestly, ends with an **Apply Today top-3**, and tailors a one-page resume
  for each shortlisted lead — same session.
- **Deterministic ops layer (no AI):** `scripts/` keep the system healthy — `writeback.py` imports your
  dashboard decisions and files resumes, `archive_logs.py` rotates resolved rows so the agent's context
  never bloats, `lint_tables.py` rejects malformed tables, `validate_run.py` refuses to accept a run whose
  claimed writes aren't actually in the logs.
- **Hooks enforce the contract:** session-start hooks sync the dashboard automatically; a Stop hook blocks
  the agent from ending a session with unpersisted logs or a stale knowledge base.
- **Compiled knowledge base (`knowledge/`):** short wiki pages (companies register, verification gotchas,
  requirement synthesis, conversion learnings) the agent maintains at the end of every run — so month-six
  runs are as cheap as week-one runs and lessons compound.
- **Local tracker:** an optional Streamlit dashboard over SQLite (`dashboard/`) for statuses, notes, and
  the Search Config tab. The markdown logs remain the source of truth; skip the dashboard entirely if you
  prefer — `views/overview.html` is the zero-install fallback.

## Quick start

1. **Copy this folder** anywhere on your computer and rename it (e.g. `MyJobSearch`).
2. **Personalize:** put your candidate name(s) in `config.json`; fill `context/candidate_profiles.md` and
   build your experience bank (`resumes/experience/` — start from the example closest to your field).
   Easiest path: install the **jobscout-setup skill** (see the repo root README) and say
   *"Set up my job search"* — it interviews you and fills all of this in.
3. **Wire the agent(s)** as described below.
4. Say **"Run the daily job search."** Prompt cheat-sheet: `PROMPTS.md`.
5. *(Optional)* dashboard: `cd dashboard && pip install -r requirements.txt && streamlit run app.py`.

Python 3.9+ is required for the scripts (they are dependency-free; only the dashboard needs pip installs).

## Wiring both agents

1. **Codex:** point it at this folder; paste `instructions/INSTRUCTIONS_CODEX.md` into its instructions.
   Its `.codex/hooks.json` hooks import dashboard truth at session start and block incomplete runs.
2. **Claude:** paste `instructions/INSTRUCTIONS_JOBSEARCH.md` into the Claude project. Its
   `.claude/settings.json` hooks mirror Codex's, and its Stop hook additionally enforces the knowledge-base
   ingest step (Claude is the primary agent — last entry in `config.json` `agents`).
3. Run order matters: Codex in the morning, Claude after. A strong lead found in the morning is applied to
   the same day.
