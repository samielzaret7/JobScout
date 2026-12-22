# Contributing to JobScout

Thanks for helping! Ground rules keep the system trustworthy for non-technical users.

## Architecture in one paragraph

Each variant folder is self-contained: markdown logs are the source of truth; `scripts/` are a
deterministic, dependency-free ops layer (Python 3.9+); hooks (`.claude/settings.json`,
`.codex/hooks.json`) enforce that agents actually persist what they claim; `knowledge/` is a compiled
wiki the agent maintains at the end of every run; the dashboard is an optional Streamlit UI over SQLite
that never overwrites user edits. `config.json` (candidates + agents) drives everything —
`scripts/jsconfig.py` is the single loader.

## Rules

1. **The three variants share one engine.** If you change a script, apply the identical change to all
   three variants (only `config.json`, hooks present, and instructions differ). CI diffs them.
2. **No personal data.** Sample content uses "Alex Doe" only. CI greps for leaked names/paths.
3. **Determinism over prompts.** If a guarantee matters (dedup, archival, validation), implement it in
   `scripts/`, not in instruction prose.
4. **Tables are an API.** The tracker parses the markdown tables; `scripts/lint_tables.py` must pass.
5. **Non-technical users are the audience.** Any new step a user must perform needs plain-language
   instructions and, ideally, automation in the setup skill instead.

## Dev quickstart

```
python claude-only/scripts/validate_run.py          # should not FAIL on a fresh tree
python claude-only/scripts/lint_tables.py claude-only/logs/*.md
python claude-only/dashboard/test_safe_html.py     # dashboard escaping; CI runs it for all variants
python .agents/skills/jobscout-setup/scripts/verify_setup.py claude-only   # expects the Alex Doe warning
```

## Releasing

Tag a version; CI attaches `dist/jobscout-setup.skill` and zips of the three variants to the release.
Update `SOURCES.md` in the skill if the repo moves.
