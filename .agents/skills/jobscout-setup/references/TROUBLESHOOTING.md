# Troubleshooting

**"python is not recognized"** — Python isn't installed or isn't on PATH. Windows: install from
python.org and tick "Add python.exe to PATH". macOS: `python3` usually exists already; use `python3`
everywhere the docs say `python`. The search loop works without Python, but archiving, validation, and
the dashboard need it.

**validate_run reports FAIL after a session** — the agent claimed writes that aren't in the logs. Reopen
the session and ask it to "fix the validation failures"; the Stop hook normally prevents this.

**Dashboard won't start** — `pip install -r dashboard/requirements.txt` first; then run
`streamlit run app.py` from inside `dashboard/`. The dashboard is optional: `views/overview.html`
(rebuilt by `python scripts/refresh.py`) is the no-install alternative.

**Tables look broken / lint fails** — run `python scripts/lint_tables.py <file>` to see the row; the
tracker parses these tables, so fix the row rather than ignoring it.

**Upgrading broke something** — the system layer is replaceable; your data isn't. Restore from your
backup (or git history if you keep the folder in git — recommended), then re-apply the upgrade replacing
only `scripts/`, `dashboard/` code, `instructions/`, and hook configs.

**Two agents (integrated) disagree** — by design Claude wins on conflicts; the lone exception is a more
authoritative ATS deep link. See the Conflict rule in the folder README.
