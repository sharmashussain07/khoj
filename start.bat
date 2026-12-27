@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe py -3.12 -m venv .venv || exit /b 1
call .venv\Scripts\activate.bat
python -m pip install -r requirements.txt || exit /b 1
pushd frontend
call npm ci || exit /b 1
call npm run build || exit /b 1
popd
alembic upgrade head || exit /b 1
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
