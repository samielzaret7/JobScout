"""Shared config loader: candidates + agents come from config.json at the repo root.

config.json shape:
  {"candidates": ["Alex Doe"], "agents": ["claude", "codex"]}

- candidates: full names; the FIRST word is the candidate's working key, used for
  markdown section headers, resume folders, and generated-file prefixes.
- agents: which model harnesses run this folder ("claude", "codex", or both).
  The LAST agent listed is the reconciler/primary (writes the shortlist, owns
  the knowledge-base ingest step).
"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _load():
    p = os.path.join(ROOT, "config.json")
    try:
        with open(p, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


CFG = _load()
CANDIDATES = [c.strip() for c in CFG.get("candidates", []) if c.strip()] or ["Alex Doe"]
AGENTS = [a.strip().lower() for a in CFG.get("agents", []) if a.strip()] or ["claude"]
PRIMARY = AGENTS[-1]          # runs last; reconciles; owns KB ingest
FIRSTS = [c.split()[0] for c in CANDIDATES]


def file_prefixes():
    """Generated-file prefixes, longest first: First_Last_, then First_."""
    pres = []
    for full in CANDIDATES:
        parts = full.split()
        if len(parts) >= 2:
            pres.append("_".join(parts) + "_")
    pres += [f + "_" for f in FIRSTS]
    return pres


def section_candidate(title):
    """Map a '## <Candidate> ...' markdown section title to a candidate first name."""
    t = title.strip().lower()
    for first in FIRSTS:
        if t.startswith(first.lower()):
            return first
    return None
