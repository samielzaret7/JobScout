#!/usr/bin/env bash
cd "$(dirname "$0")/.."
python scripts/validate_run.py "$@"
