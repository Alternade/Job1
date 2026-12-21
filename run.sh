#!/usr/bin/env bash
# Local run: http://localhost:8000
cd "$(dirname "$0")/backend"
[ -d .venv ] || python3 -m venv .venv
. .venv/bin/activate
pip install -q -r requirements.txt
uvicorn main:app --port 8000
