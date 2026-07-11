# Prompts Cheat-Sheet — everything you can type into the JobSearch project

One merged Cowork project (Opus) handles search + resumes. Codex runs separately each morning before it. Copy any line below verbatim and fill the brackets.

## Daily operation

| You type | What happens |
|---|---|
| **Run the daily job search.** | Full daily session: imports your dashboard statuses (`writeback.py`), checks lead freshness, reconciles this morning's Codex run, adds ~5 strong verified leads, ends with the **Apply Today top-3** and tailors those resumes in the same chat. |
| **Run the weekly review.** | Claude runs `scripts/weekly_stats.py` (the numbers: responses per lane, days-to-response, ATS-coverage correlation, follow-up list — no AI), then interprets them → writes `weekly_analysis/weekly_analysis_YYYY-W##.md` with recommendations and a **Proposed config changes** block you can apply in the dashboard's ⚙️ tab. Also lints `knowledge/` against the live logs. Run Fridays. |
| **What do we know about [company/topic]?** | Answers from the compiled knowledge base (`knowledge/` — companies register, verification gotchas, conversion learnings) instead of re-reading months of logs; files genuinely reusable answers back into the KB. |
| **Log that [candidate] applied to [company] today.** | Appends a full row to `logs/job_application_log.md` (incl. which resume file) and marks the pipeline row Applied. Changing the status in the dashboard works too — it gets imported at the next session. |
| **[Company] responded / rejected / invited [candidate] to interview.** | Updates the **Response** column in the application log — this is the system's only outcome signal; report every response. |

## Resumes (works for ANY lead, including ones you find yourself)

| You type | What happens |
|---|---|
| **Run ResumeTailor for [candidate] for [company] [role] (link).** | Clones the golden template, fills it from the experience bank + live JD (keywords mirrored where truthful), saves .docx + PDF to `resumes/generated/`, runs the ATS coverage scorer (target ≥ 70%), logs to `resumes/resume_index.md`. Tier-1 roles also get a short cover letter. The dashboard's 📋 button copies this exact line for any lead. |
| **Write a cover letter for [candidate] for [company].** | ≤ 200-word tailored letter in the candidate's voice (automatic for Tier-1 tailoring; use this for other tiers). |
| **Make this resume the new template for [candidate].** | Promotes a hand-tuned resume's *format* to `resumes/templates/<Candidate>_Template.docx` (future resumes inherit the look). |
| **Learn from [candidate]'s [company] resume.** | Captures your hand-edited *wording* back into the experience bank (voice + approved phrasings) — how the drafts get sharper over time. |

## Experience banks (keeping content fresh — same command for jobs AND projects)

| You type | What happens |
|---|---|
| **Add this to [candidate]'s experience bank: …** | Appends a structured entry (Problem / Built / Impact / skill tags / bullet variants). Claude asks follow-up questions if details are missing. Use it for new jobs, new projects on existing jobs, and personal/side projects (Projects/Portfolio section). |
| **Add [X] project to [candidate]'s experience bank. Ask me any questions.** | Same as above, interview-style — exactly the flow for growing the project inventory. |
| **Build [candidate]'s experience bank.** | First-time interview to create a bank for a new candidate. |
| **Complete [candidate]'s experience bank.** | Reads `resumes/experience/NEEDS_FROM_<CANDIDATE>.md` (if present) and interviews them item by item (dates, skills, projects, older experience). Run once per candidate — it unblocks resume quality. |

## Maintenance (rare)

| You type | What happens |
|---|---|
| **Refresh the style guide.** | Re-derives the format notes in `resumes/RESUME_WRITING_STYLE_GUIDE.md` from the current golden template. |
| **Re-verify the pipeline.** | Checks every Pending Apply / Hold — Verify lead's link in Chrome and updates statuses (do this when `validate_run.py` warns about overdue leads). |

## Changing search parameters (no prompts needed)

Open the dashboard → **⚙️ Search Config** tab. Term/season (e.g., switch a student candidate to the next semester when the term turns), geographies, comp rules, priority lanes, and temporary overrides (with an expiry date so they revert themselves) all live there. Saving regenerates `context/search_config.md` — both models read it at the start of every run, so the next search simply targets the new parameters.

## Scripts (no AI — run from the folder, or double-click the .bat)

Most of these run automatically via the repo hooks (`.claude/settings.json` / `.codex/hooks.json`) at session start/end; run them by hand only outside a hooked session.

```
python scripts/writeback.py        # dashboard statuses/notes -> logs; auto-files resumes; demotes overdue leads; chains archive+refresh
python scripts/validate_run.py     # did both models write everything? + overdue re-verify warnings
python scripts/refresh.py          # rebuild consolidated run files + HTML views
python scripts/weekly_stats.py     # weekly conversion numbers for the Friday review
python scripts/archive_logs.py     # prune resolved pipeline rows + rotate old signal weeks (loss-free)
python scripts/lint_tables.py      # markdown-table sanity check on the parsed logs
python scripts/ats_coverage.py <JD.txt> <resume.docx>   # keyword coverage %, matched + missing terms
```

## The habit that matters most

After every application: **2 minutes of outreach** — find the recruiter or hiring manager on LinkedIn, send a short note naming the role and one specific reason you fit, and check for anyone who could refer you. Tailored resumes get you past the ATS; the outreach gets you read.
