# Company Register

Last updated: (setup)

The compact memory of every company evaluated: its ATS, verification quirk, eligibility constraint,
current status, and candidate + lane. Read a row here instead of re-scanning run files. **Statuses can go
stale — the live pipeline/application logs win on conflict; refresh rows on ingest.** A company graduates to
its own `companies/<slug>.md` page only when its notes outgrow a row (see [[KNOWLEDGE_BASE]]).

Status legend: **Applied** · **Pending** (Pending Apply) · **Hold** (Hold — Verify) · **Skipped** (User Skipped) ·
**Dead** (Expired/stale).

## <Candidate> — active (Pending / Hold)
| Company | ATS | Status | Lane | Note |
|---|---|---|---|---|

## <Candidate> — applied
(none yet)

## Dead / excluded digest (don't re-surface unless freshly re-verified from the official board)
Full detail: `logs/stale_and_excluded_links.md`. Recurring dead-signal patterns in [[verification-and-eligibility]].

---
**Related:** [[index]] · [[verification-and-eligibility]] · [[conversion-learnings]] · [[requirements-synthesis]]
