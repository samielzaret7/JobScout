# JobScout — an AI-run job search you own

JobScout turns the daily grind of a job search into a repeatable loop: an AI agent **finds and verifies
live postings** (real rendered ATS pages — no dead links), **tracks everything** locally, **tailors a
one-page, ATS-scoring resume** to each shortlisted role in the candidate's own voice, and **gets smarter
every week** via a compiled knowledge base and a Friday review. Everything lives in a folder of plain
markdown + a small SQLite tracker on your machine. No server, no account, nothing phones home.

It works for any field — the example experience banks in `*/resumes/experience/examples/` cover
marketing, operations, healthcare/research, and software.

## Install (pick your AI)

| You use…                                    | Do this                                                                                                                                                                                                                                     |
| ------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Claude** (Cowork / Claude Code / desktop) | Download `dist/jobscout-setup.skill` from the latest release and open it (one click: "Save skill") — then tell Claude: **"Set up my job search."**                                                                                          |
| **Codex** (ChatGPT app / Codex CLI / IDE)   | Run `$skill-installer` pointing at this repository (or clone the repo — the skill in `.agents/skills/` is picked up automatically) — then tell Codex: **"Set up my job search."**                                                           |
| **Both**                                    | Install the skill on either one and say "Set up my job search" → choose "Claude and Codex together". Then install the skill on the second platform and say "Set up my job search" again — it detects the existing folder and just attaches. |
| **Neither / manual**                        | Copy a variant folder (below), open its README, and follow the Quick Start.                                                                                                                                                                 |

The setup skill interviews you (who you are, what roles, where, salary floor), builds your experience
bank from your current resume, wires the agent instructions and hooks, and runs a verification pass —
you never touch a terminal.

## The three variants

| Folder | Use it if you have… | Who does the work |
|---|---|---|
| [`claude-only/`](./claude-only) | only Claude | one Claude project: discovery, verification, tiering, shortlist, resumes |
| [`codex-only/`](./codex-only) | only Codex | one Codex agent: the same full loop |
| [`integrated/`](./integrated) | both | Codex discovers (first); Claude reconciles, shortlists, and tailors (second) |

All three share the same engine:

- **Deterministic ops layer** (plain Python, no AI): dashboard writeback, resolved-row archiving so logs
  never bloat, markdown-table linting, and a validator that refuses to accept a run whose claimed writes
  aren't in the logs.
- **Hook enforcement**: session-start hooks sync state automatically; a Stop hook blocks the agent from
  ending a session with unpersisted logs or a stale knowledge base. Works in both Claude and Codex
  harnesses (`.claude/settings.json` / `.codex/hooks.json`).
- **Compiled knowledge base** (`knowledge/`, Karpathy LLM-wiki pattern): companies register, verification
  gotchas, requirement synthesis, conversion learnings — updated at the end of every run
  (hook-enforced), so the agent reads short current pages instead of months of logs.
- **Local tracker**: optional Streamlit dashboard (statuses, notes, Search Config tab) over SQLite;
  markdown stays the source of truth; `views/overview.html` is the zero-install fallback.
- **Multi-candidate**: one folder can run a search for several people (`config.json`).

## Repository layout

```
claude-only/  codex-only/  integrated/     the three ready-to-copy variants
.agents/skills/jobscout-setup/             the setup/upgrade skill (agent-skills standard; works on Claude AND Codex)
dist/jobscout-setup.skill                  one-click install package for Claude
.github/workflows/ci.yml                   lint + validators on every PR
```

## Contributing

See [CONTRIBUTING.md](./CONTRIBUTING.md). The short version: the variants are generated from one shared
engine — change scripts once, mirror to all three, and CI must stay green (`lint_tables`, `validate_run`,
`verify_setup`, and a personal-data sweep).

## License

MIT — see [LICENSE](./LICENSE).
