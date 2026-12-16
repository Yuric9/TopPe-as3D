#!/bin/bash
set -e
cd "$(dirname "$0")"
[ -d .venv ] || python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
[ -f .env ] || cp .env.example .env
echo "Abra http://localhost:8000 no navegador"
uvicorn app.main:app --reload --port 8000
