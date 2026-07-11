---
name: jobscout-setup
description: Set up, personalize, or upgrade a JobScout folder — an AI-run daily job search with verified leads, a local tracker, and ATS-tailored resumes. Triggers: "set up my job search", "install JobScout", "set up JobScout", "start a job search system", "upgrade my JobScout folder". Not for running the daily search itself (the installed folder's own instructions handle that).
---

# JobScout Setup

You are installing **JobScout** for this user: a folder-based, agent-run job-search system (daily verified
leads, a local tracker, ATS-tailored one-page resumes, and a self-maintaining knowledge base). Your job is
to get them from nothing to a personalized, verified, working folder — **without the user ever touching a
terminal**. Run every command yourself. Speak plainly; the user may be non-technical.

## Step 0 — Detect the situation

1. **Platform:** are you Claude (Claude Code / Cowork / desktop app) or Codex (ChatGPT app / Codex CLI)?
   You know which you are; don't ask.
2. **Existing install?** If the target folder already contains `config.json` + `scripts/validate_run.py`,
   this is an ATTACH or UPGRADE, not a fresh install — see "Attach / upgrade" at the bottom.
3. **Python available?** Run `python --version` (or `python3`). 3.9+ is required for the ops scripts.
   If missing, tell the user the search loop still works but the automatic housekeeping (archiving,
   validation, dashboard) will be off until Python is installed, and offer to continue anyway.

## Step 1 — Ask three questions (one message, then stop and wait)

1. **Which AI will run the search?** — "Just this one" (default) / "Claude and Codex together"
   (only offer the pair if they actually have both).
2. **Who is the search for?** — name(s); one folder supports multiple candidates.
3. **Where should the folder live?** — suggest a sensible default like `Documents/JobScout`.

## Step 2 — Get the template

Pick the variant: `claude-only` (you are Claude, single agent), `codex-only` (you are Codex, single
agent), or `integrated` (both). Then, in order of preference:

1. **Repo checkout:** if this skill is running from inside the JobScout repository (a sibling
   `../../../<variant>/` folder with `config.json` exists relative to this SKILL.md), copy that variant
   folder to the user's chosen location.
2. **Download:** otherwise fetch the latest release archive from the JobScout GitHub repository (URL in
   `references/SOURCES.md`), extract, and copy the variant folder.

## Step 3 — Personalize (the interview)

Work through this conversationally — a few questions at a time, not a wall of forms:

1. `config.json` — set `candidates` to the real name(s). Leave `agents` as the variant shipped it.
2. `context/candidate_profiles.md` — for each candidate: background, strongest skills with evidence,
   honest gaps, and what they must NOT be marketed as. Identity only — targeting lives in search config.
3. **Targeting** — seeking (full-time / internship), term/season if a student, geographies, compensation
   floor, priority lanes, deprioritized lanes. Write these into `context/search_config.md` now; they
   become dashboard-editable once the dashboard runs.
4. **Experience bank** — ask the user to paste or upload their current resume. Build
   `resumes/experience/<Candidate>_experience.md` from it using the structure in
   `resumes/experience/EXPERIENCE_BANK_TEMPLATE.md` (Problem / Built / Impact, bullet variants, skill
   tags, a voice note). Point them to `resumes/experience/examples/` if they want a model for their field.
   Record anything missing in `resumes/experience/NEEDS_FROM_<CANDIDATE>.md`.
5. **Golden template** — if they have a .docx resume whose look they like, save it as
   `resumes/templates/<Candidate>_Template.docx`. Otherwise note that the first tailored resume will
   need a template promoted from it ("Make this resume the new template for <candidate>").
6. `knowledge/` — replace the Alex Doe sample page in `knowledge/candidates/` with one digest per real
   candidate; update `knowledge/index.md`; change the `[SETUP-DATE]` line in `knowledge/log.md` to today.
7. Remove sample content that no longer applies (Alex Doe pages) once real ones exist.

## Step 4 — Wire the agent instructions

- **Claude variants:** tell the user to paste `instructions/INSTRUCTIONS_JOBSEARCH.md` into their Claude
  project's instructions (walk them through where that is on their surface). Hooks in
  `.claude/settings.json` activate automatically when working in the folder.
- **Codex variants:** paste `instructions/INSTRUCTIONS_CODEX.md` into the Codex project instructions or
  reference it from `AGENTS.md`. Hooks in `.codex/hooks.json` activate automatically.
- **Integrated:** do both, and explain the order: Codex in the morning, Claude after.

## Step 5 — Verify (never skip)

Run from the new folder:

1. `python scripts/validate_run.py` — expect PASS/WARN (no runs exist yet; that's fine — FAIL on missing
   logs is not).
2. `python scripts/lint_tables.py logs/job_pipeline_log.md logs/job_application_log.md` — expect clean.
3. Confirm `config.json` parses and the candidate folder(s) exist under `resumes/generated/`.

If the user wants the dashboard: `pip install -r dashboard/requirements.txt`, then show them the one
command (`streamlit run app.py` from `dashboard/`) or the `run_dashboard` wrapper for their OS.

## Step 6 — Hand off

Tell the user, in plain words: where the folder is, the one sentence that starts each day
(**"Run the daily job search."**), where the prompt cheat-sheet lives (`PROMPTS.md`), the Friday habit
(**"Run the weekly review."**), and the most important human habit — 2 minutes of LinkedIn outreach after
every application. Offer to run the first daily search now.

## Attach / upgrade (existing folder)

- **Attach (integrated, second platform):** the folder exists and `config.json` already lists your agent —
  just do Step 4 for your platform and verify (Step 5). Do not re-scaffold or overwrite data.
- **Upgrade:** fetch the latest release, then replace ONLY the system layer — `scripts/`, `dashboard/`
  (code files, never `jobscout.db`), `instructions/`, hook configs, `knowledge/KNOWLEDGE_BASE.md` — and
  never touch `logs/`, `job_runs/`, `resumes/`, `knowledge/` data pages, `context/` personalized files, or
  `config.json`. Run Step 5 afterward. See `references/TROUBLESHOOTING.md` for sync/rollback notes.
