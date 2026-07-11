#!/usr/bin/env python3
"""Post-setup smoke test for a JobScout folder. Usage: python verify_setup.py <folder>"""
import json
import os
import subprocess
import sys


def main():
    root = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else ".")
    problems = []

    cfg_path = os.path.join(root, "config.json")
    try:
        cfg = json.load(open(cfg_path, encoding="utf-8"))
        cands = cfg.get("candidates") or []
        agents = cfg.get("agents") or []
        if not cands:
            problems.append("config.json has no candidates")
        if not agents:
            problems.append("config.json has no agents")
        if cands == ["Alex Doe"]:
            problems.append("config.json still lists the sample candidate 'Alex Doe' — personalize it")
    except (OSError, ValueError) as e:
        problems.append("config.json unreadable: %s" % e)
        cands, agents = [], []

    for rel in ("scripts/validate_run.py", "scripts/lint_tables.py", "scripts/writeback.py",
                "logs/job_pipeline_log.md", "logs/job_application_log.md",
                "knowledge/KNOWLEDGE_BASE.md", "PROMPTS.md"):
        if not os.path.exists(os.path.join(root, rel)):
            problems.append("missing: " + rel)

    if "claude" in agents and not os.path.exists(os.path.join(root, ".claude", "settings.json")):
        problems.append("agents include claude but .claude/settings.json is missing")
    if "codex" in agents and not os.path.exists(os.path.join(root, ".codex", "hooks.json")):
        problems.append("agents include codex but .codex/hooks.json is missing")

    for c in cands:
        first = c.split()[0]
        if not os.path.isdir(os.path.join(root, "resumes", "generated", first)):
            problems.append("no resumes/generated/%s/ folder (create active/ applied/ archived/)" % first)

    lint = os.path.join(root, "scripts", "lint_tables.py")
    if os.path.exists(lint):
        r = subprocess.run([sys.executable, lint,
                            os.path.join(root, "logs", "job_pipeline_log.md"),
                            os.path.join(root, "logs", "job_application_log.md")],
                           capture_output=True, text=True, cwd=root)
        if r.returncode != 0:
            problems.append("table lint failed:\n" + (r.stdout or r.stderr))

    if problems:
        print("SETUP CHECK: %d problem(s)" % len(problems))
        for p in problems:
            print("  - " + p)
        sys.exit(1)
    print("SETUP CHECK: PASS — folder looks ready. Say 'Run the daily job search.' to start.")


if __name__ == "__main__":
    main()
