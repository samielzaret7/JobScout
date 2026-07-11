# Job Pipeline Log

ACTIVE leads only — resolved rows (Applied / Expired / User Skipped) are rotated to `logs/archive/` by
`scripts/archive_logs.py`. One row per lead; exactly 11 columns; User Notes under ~50 words (full analysis
lives in the run file). Never delete or rewrite `[user: …]` note fragments.

| Date Found | Run Source | Company | Role | Location | Link | Fit Tier | Fit Score | Status | User Notes | Re-Verify By |
|---|---|---|---|---|---|---|---|---|---|---|
