# ResumeTailor — Detailed Tailoring Procedure

> **Role change 2026-06-10:** ResumeTailor is no longer a separate Cowork project — it is folded into the merged **JobSearch** project (`instructions/INSTRUCTIONS_JOBSEARCH.md`, everything on Opus). This file remains the **authoritative detailed procedure** for tailoring, referenced by the merged instructions, and works standalone: bring any job link — including leads found outside the automation — with *"Run ResumeTailor for [candidate] for [company] [role] (link)."*
>
> Additions since the split-project era: save the JD text to `resumes/generated/<Candidate>/active/<Candidate>_<Company>_JD.txt`; after building the resume run `python scripts/ats_coverage.py <JD.txt> <resume.docx>` (target ≥ 70%) and log the % in the ATS Coverage column of `resumes/resume_index.md`; Tier-1 roles get a short tailored cover letter by default; remind the user of the post-apply outreach step (LinkedIn message to recruiter/hiring manager + referral check).

## Folder to point this project at

```
your JobScout folder
```

## The framework — four separate things

A tailored resume is assembled from four sources, each with one home:

| Layer | File(s) | Role |
|---|---|---|
| **Profile** (strategy) | `context/candidate_profiles.md` | who the candidate is, target roles, positioning, comp |
| **Experience Bank** (content + voice) | `resumes/experience/<Candidate>_experience.md` | their real projects, quantified impact, **bullet variants in their own voice**, and a **Voice section** |
| **Golden Template** (format) | `resumes/templates/<Candidate>_Template.docx` | the approved one-page layout + hyperlinked contact block |
| **Generated** (output) | `resumes/generated/<Candidate>/{active,applied,archived}/` | one tailored resume per application, filed by candidate and status |

### Generated-folder layout (added 2026-06-24)

Output is organized **per candidate, then by status** so it's fast to find the right file at apply time:

```
resumes/generated/
  <Candidate>/  active/  applied/  archived/   (one folder per candidate in config.json)
```

- **active/** — newly tailored, not yet applied. New resumes always go here.
- **applied/** — moved here when the job is marked Applied / Interviewing / Rejected.
- **archived/** — moved here when the job is marked Not Interested / No Longer Available / Archived / Duplicate.

You do **not** move files by hand on a status change: `scripts/writeback.py` does it automatically at the next session start, matching files to the job by **candidate + company name** (so a resume that drops the role from its filename still moves, as long as it keeps the company), and it moves the cover letter and JD alongside. Move a file manually only if the user asks.

**Clean up after every export.** The docx→PDF step leaves LibreOffice scratch (`lu*.tmp`, `.~lock.*#`) in the folder. Delete it at the end of each run, or run `python scripts/clean_generated.py`. These are also git-ignored.

Plus **`resumes/RESUME_WRITING_STYLE_GUIDE.md`** — the **single authoritative guide** for writing, voice, format, and ATS (follow it closely); and `resumes/resume_index.md` (log of generated resumes).

## How to tailor a resume — clone, don't regenerate

Build a resume by **opening the golden template `.docx` and replacing its content**, so all formatting (hyperlinks, headings, layout) is inherited. Never regenerate the docx from scratch (you'd lose the hyperlinks).

Steps when asked *"Run ResumeTailor for [candidate] for [company] [role] (link)"*:

1. Read `resumes/experience/<Candidate>_experience.md` (content + Voice section), `context/candidate_profiles.md` (positioning), **`resumes/RESUME_WRITING_STYLE_GUIDE.md` (the authoritative writing, voice, format, and ATS rules — follow it closely)**.
2. Read the **job post** at the link (use Chrome if it's JS-rendered) — pull real requirements and keywords.
3. Open the golden template `resumes/templates/<Candidate>_Template.docx` (use the docx skill).
4. Choose the **emphasis** for this JD from the experience bank's bullet variants and positioning note (SWE/QA vs data/analytics vs backend) — there is **one template per candidate**; emphasis comes from content, not a different template.
5. Rewrite the **"WHY THIS ROLE"** opener for this specific job, swap in the best-matching projects/bullets (in the candidate's voice), and keep it to **one page**.
6. Save to `resumes/generated/<Candidate>/active/<Candidate>_<Company>_<Role>.docx` (`<Candidate>` folder = the candidate's first name), export the PDF beside it, then delete the LibreOffice scratch. Add a row to `resumes/resume_index.md`. Produce a cover letter only if asked.

## ATS & resume best practices (apply to every resume)

Resumes are first read by an Applicant Tracking System (ATS) that ranks by keyword match, then skimmed by a recruiter in ~7 seconds. Optimize for both.

**Keywords — the biggest lever:**
- **Mirror the job description.** Pull the JD's exact skills, tools, and qualification phrases and use them verbatim *where they are genuinely true*. The headline, summary, and skills line are rebuilt from the JD every run — never hardcoded. Match them against the candidate's **Skills inventory** in the experience bank.
- Use the JD's keywords **where genuinely true** — don't restate the whole posting. Place the most important matched terms in the summary, the skills line, and the bullet that proves them.
- **Front-load:** terms in the summary and in the *first bullet* under each job carry the most weight — place the most important matching keywords there.
- **Spell out + acronym:** include both forms — "Continuous Integration (CI/CD)", "REST / SOAP APIs".
- **Echo the job title** where truthful (e.g., frame as "QA Automation" for a QA Automation role).
- **Never keyword-stuff** or use hidden/white text — modern ATS and recruiters penalize it. Only claim real skills from the experience bank.

**Formatting that parses cleanly:**
- Single-column, reverse-chronological, **standard section headings** (Experience, Skills, Education).
- System font (Arial / Calibri / Helvetica), 10–12 pt, text-selectable.
- No tables, text boxes, images, or multi-column layouts for content the ATS must read; never put contact info *only* in a header/footer.
- The golden templates use a one-page "story" format — keep it **single-column and table-free**, including **no closing "interview-task" table at the bottom (drop it; use paragraphs)**. If a template drifts toward columns/tables, flag it (single-column .docx parses ~97% of fields vs ~71% for two-column). Output `.docx` (parses best); also export a text-selectable PDF.

**Writing:**
- **Quantify** every achievement ($, %, time, scale): *action verb + what you did + measurable impact.*
- Lead bullets with **strong, varied action verbs** chosen to fit the work (Engineered, Developed, Deployed, Automated, Re-architected, Integrated, Delivered, Configured, Led, Managed…); never start every line with the same verb. Avoid only weak/passive phrasing ("responsible for", "assisted with"). Keep bullets 1–2 lines.
- **Summary / "WHY THIS ROLE":** 2–3 sentences of tailored value proposition — no generic objective.
- Tailor every resume; never send a generic one.

**Verify (optional):** run the output through an ATS scanner (Jobscan, Rezi); aim for ≥ 70% match (80%+ is strong).

## Write for a busy recruiter — earn the stop

A recruiter skims 50+ resumes a day in seconds. Before finalizing, answer honestly: **"Why would this recruiter stop on this one? What makes it stand out from the stack?"** Then make sure that answer is visible in the **top third** of the page.
- Lead with the strongest, most role-relevant evidence (biggest system, scale, or outcome) up front, not buried.
- Show, don't assert: a concrete system plus a number beats "expert in…".
- The opener connects the candidate's real work to *this* role through evidence, not by declaring a perfect match.

## Sound human, not AI-generated

Follow `resumes/RESUME_WRITING_STYLE_GUIDE.md` in full. The essentials (these are the tells recruiters now read as AI-written):
- **No em dashes** in prose — the #1 AI tell. Use periods and commas, or split into a second sentence.
- **Vary verbs and sentence length.** Avoid uniform, perfectly parallel, formulaic lines.
- **No corporate buzzwords / filler**: leverage, robust, seamless, ecosystem, synergy, "maps directly," "the through-line," "perfect fit," "brings together the areas."
- **Integrate metrics into the result** — explain what changed and why it matters; don't list numbers side by side.
- **Evidence before claims**; natural alignment, not forced equivalence; don't restate the whole posting.
- **No displacement language** ("replaced a 3-person team", "eliminated 2 roles") — reframe as reduced cost / time / manual effort or added capacity.
- Preserve qualifiers ("approximately", "estimated"); never invent a technology, volume, client, or result.

## Transferable (non-technical) experience

A candidate's non-technical background (sales, teaching, service, operations, licensure) is **transferable signal** — include it when the role values client-facing, implementation, or operations skills. It supports: relationship management, guiding people through complex processes, documentation, competing deadlines, and end-to-end ownership. Use plain, role-appropriate language. Compress to one line if space is tight; omit it for purely deep-technical roles where it adds no signal.

## Commands you'll use

1. **Run ResumeTailor** — *"Run ResumeTailor for [candidate] for [company] [role] (link)."* (the dashboard copy-button emits this.)
2. **Build experience bank (first time)** — *"Build <candidate>'s experience bank."* → interview-style; produce `resumes/experience/<Candidate>_experience.md` in the standard structure (Contact, Voice, Positioning, Experience with per-project bullet variants + skill tags).
3. **Add experience** — *"Add this to <candidate>'s experience bank: …"* → append one structured project entry (new job or new project on an existing job).
4. **Promote format** — *"Make this resume the new template for <candidate>."* → copy the hand-tuned resume over `resumes/templates/<Candidate>_Template.docx` (format only).
5. **Learn from this resume** (voice & content) — *"Learn from <candidate>'s <company> resume."* → read the edited resume, refresh that candidate's **Voice section**, and fold the improved phrasings into the relevant projects' **bullet variants**. This is how each candidate's writing voice gets sharper over time.
6. *(optional)* **Refresh the style guide** — update the format notes in `resumes/RESUME_WRITING_STYLE_GUIDE.md` from the current golden template.

## All candidates are symmetric

Every candidate in `config.json` has a profile (in `context/candidate_profiles.md`), an experience bank (`resumes/experience/<Candidate>_experience.md`), and a golden template (`resumes/templates/<Candidate>_Template.docx`). Use whichever the request names. If a bank has an open-items file (`NEEDS_FROM_<CANDIDATE>.md`), fill those as the candidate provides them.

## Logging an application (optional, in this project)

*"Log that [candidate] applied to [company] today."* → append a row to `logs/job_application_log.md` (Date, Candidate, Company, Role, Link, Status=Applied, Notes). The dashboard picks it up on next sync. (Or mark it Applied directly in the dashboard.)

## Do NOT

- Do not run the job search or edit `logs/job_pipeline_log.md`, `job_runs/`, `logs/requirements_signal_log.md`, `logs/stale_and_excluded_links.md`, or `logs/consolidation_log.md`.
- Do not edit `jobscout.db` or anything under `dashboard/`.
- This project only writes under `resumes/` (and optionally `logs/job_application_log.md`).

## Which model to use

**Default to Sonnet.** Tailoring is well-scoped (read a JD + the experience bank, clone a template, swap content) — Sonnet does it well, fast, and cheap, preserving your Opus budget for the daily search. Switch to **Opus** for a few high-stakes / dream roles where narrative polish or a tricky pivot story matters. Remember: the model is chosen when you **start the chat** (you can't switch mid-session), so start the chat on the model you want.
