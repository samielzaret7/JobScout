# Job Scout Agents Context Pack

Last updated: 2026-05-26

This folder contains the reusable context for the job-search agent pipeline for Candidate B and Candidate A.

Use this pack when running JobScout, ResumeTailor, ApplicationLogKeeper, or WeeklyAnalysis.

## Context Files

- `agent_master_prompt.md`: Thin orchestration prompt. Lists all context files, agent responsibilities, and scheduling. Start here.
- `candidate_profiles.md`: Profile summaries, target roles, and honest positioning for Candidate B and Candidate A.
- `job_search_rules.md`: Tier-targeting rules, verification standards, and requirement-signal-logging rules. Source of truth for JobScout behavior.
- `job_application_log.md`: Applications submitted so far. Do not recommend these as new opportunities.
- `stale_and_excluded_links.md`: Leads that should not be reused unless freshly verified from the employer board.
- `prior_role_leads.md`: Prior leads and companies discussed with the user, including re-verification requirements and user notes. Check before recommending any company that appeared here.
- `job_pipeline_log.md`: Rolling pipeline of leads found but not yet applied. JobScout reads this before each run and updates it after. Statuses: Pending Apply, Hold — Verify, User Skipped, Applied, Expired.
- `requirements_signal_log.md`: Running log of job requirements for weekly repeated-vs-one-off pattern analysis.
- `resume_artifacts.md`: Index of created resume and cover-letter files.
- `samiel_resume_examples.md`: Notes from Candidate A's Veeva and Further resume examples for tailoring guidance.

## Agent Definitions

- `Agents/job_scout_definition.py`: JobScout — finds, verifies, and ranks live job leads. Includes Pydantic input/output schema, system rules, verification rules, and starter candidate profiles.
- `Agents/resume_tailor_definition.py`: ResumeTailor — tailors resumes to specific postings and produces DOCX artifacts.
- `Agents/application_log_keeper_definition.py`: ApplicationLogKeeper — records applications, tracks status, and manages resume retention.
- `Agents/weekly_analysis_definition.py`: WeeklyAnalysis — reads the week's requirement signal rows, counts repeated vs one-off tags, and produces the filled weekly summary table.

## Output Folders

- `job_runs/`: Markdown summaries from each JobScout run, named `job_scout_run_YYYY-MM-DD.md`.
- `resume_artifacts/`: Generated DOCX resumes and cover letters.

## Scheduling

- JobScout runs Monday–Friday at 8:30 AM local time. Output saved to `job_runs/`.
- WeeklyAnalysis runs Fridays after the morning JobScout run.

## Core Principle

Do not trust a job just because a deep link renders. A valid lead must be live on the employer or ATS page and, when possible, discoverable from the company's current jobs board.

Do not treat "Software Engineer" or "Software Developer" as automatically relevant. JobScout prioritizes automation, data, internal tools, business systems, dashboards, integrations, RPA, APIs, QA automation, and Python/SQL-heavy work that bridges the candidates' existing experience into software development.
