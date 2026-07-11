# Job Scout — a two-agent job search system

This is Job Scout (May–June 2026): a pair of AI-agent "context packs" that run a structured, repeatable job search — one folder for a **Claude** agent, one for a **Codex** agent, each self-contained.

## What it does

Each agent folder gives its model everything it needs to run a disciplined daily job search:

- **Agent contracts** (`Agents/*.py`) — pydantic definitions for the four agents: **JobScout** (find and
  verify live roles, exclude stale/applied leads, return a ranked, tiered list), 
    **ResumeTailor** (tailor a one-page resume per role), 
	**ApplicationLogKeeper** (record every application),
	**WeeklyAnalysis** (weekly conversion review).
- **The master prompt** (`agent_master_prompt.md`) — how the agents behave, in plain language.
- **The rulebook** (`job_search_rules.md`) — live-posting verification, tiering (Tier 1–4), dedup rules, and per-candidate search bias.
- **Rolling logs** — application log, pipeline log, requirements-signal log, stale/excluded links — plain markdown tables the agents read and write. (This copy ships the formats with the personal data rows removed.)
- **Resume machinery** — an artifacts folder and per-candidate profiles feeding the tailoring agent.

## Layout

```
Job Scout Claude Agent/   the pack wired for a Claude-based agent
Job Scout Codex Agent/    the same system wired for a Codex-based agent
```

Pick the folder matching your model, fill in `candidate_profiles.md`, and point your agent at the folder with `agent_master_prompt.md` as its instructions.

## License

MIT — see [LICENSE](./LICENSE).
