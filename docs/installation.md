# Installation & Windows Setup

## Prerequisites
- Python 3.12 (`py -3.12` on Windows)
- Node.js 24+ with npm

## Local Setup (Windows / Linux)
```sh
python -m venv .venv
# Windows: .venv\Scripts\activate.bat  |  Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
# Optional transformer embeddings: python -m pip install -r requirements-ml.txt
cd frontend && npm ci && npm run build && cd ..
alembic upgrade head
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```
Or run `start.bat` on Windows. Copy `.env.example` to `.env` for production settings (`APP_ENV=production`, `JWT_SECRET_KEY`, `CORS_ORIGINS`, optional `AI_PROVIDER=groq`).
