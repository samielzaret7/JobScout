#!/usr/bin/env python3
"""
SessionStart hook (Claude Code + Codex): make Step 0 un-skippable.

Runs writeback.py (dashboard truth -> markdown, resume filing, note sync,
overdue demotions, then archive + context regeneration + view refresh) and
validate_run.py (did the last runs persist everything? what's overdue?).
Stdout is injected into the session's context, so the model starts every run
already knowing the dashboard state instead of being told to go look.
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(label, args):
    print("=== %s ===" % label)
    r = subprocess.run([sys.executable] + args, cwd=ROOT,
                       capture_output=True, text=True, timeout=540)
    out = (r.stdout or "") + (("\n" + r.stderr) if r.stderr else "")
    print(out.strip() or "(no output)")
    return r.returncode


def main():
    print("JobScout SessionStart hook — dashboard truth imported automatically:")
    run("writeback (dashboard -> logs, archive, context files, views)",
        [os.path.join(ROOT, "scripts", "writeback.py")])
    run("validate_run (persistence + freshness)",
        [os.path.join(ROOT, "scripts", "validate_run.py")])
    print("=== end SessionStart hook — search parameters are in context/search_config.md ===")


if __name__ == "__main__":
    main()
