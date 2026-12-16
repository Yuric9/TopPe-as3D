@echo off
cd /d "%~dp0"
if not exist .venv python -m venv .venv
call .venv\Scripts\activate.bat
pip install -r requirements.txt
if not exist .env copy .env.example .env
echo Abra http://localhost:8000 no navegador
uvicorn app.main:app --reload --port 8000
