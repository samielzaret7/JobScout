# Job Pipeline Log

Last updated: 2026-06-02

Purpose:
Rolling log of leads that have been found and evaluated but not yet applied to. These carry forward between runs. JobScout checks this file before searching so it does not re-surface leads already in the pipeline, and updates statuses after each run.

## Status Definitions

- **Pending Apply** — Verified or near-verified lead the user has not acted on yet. Carry forward to next run.
- **Hold — Verify** — Lead looks strong on JD content but the application page could not be confirmed live. User or agent should check the link manually before applying.
- **User Skipped** — User reviewed and chose not to apply. Keep for record; do not resurface.
- **Applied** — User submitted an application. Move to job_application_log.md and remove from this file.
- **Expired** — Link confirmed dead or role filled after being added here. Move to stale_and_excluded_links.md.

## Re-Verify Rule

Any lead in **Pending Apply** or **Hold — Verify** that is older than 7 days should be flagged with a re-verify note. Job postings expire fast — do not assume a lead from a prior run is still live.

---

## Candidate A

| Date Found | Run Source | Company | Role | Location | Link | Fit Tier | Fit Score | Status | User Notes | Re-Verify By |
|---|---|---|---|---|---|---|---|---|---|---|
|---|---|---|---|---|---|---|---|---|---|---|

---

## Candidate B

| Date Found | Run Source | Company | Role | Location | Link | Fit Tier | Fit Score | Status | User Notes | Re-Verify By |
|---|---|---|---|---|---|---|---|---|---|---|
|---|---|---|---|---|---|---|---|---|---|---|

*(Data rows from the original working copy were removed for publication — 27 row(s). The formats above are the system contract.)*
