#!/usr/bin/env bash
cd "$(dirname "$0")"
pip install -r requirements.txt || pip install -r requirements.txt --break-system-packages
streamlit run app.py
