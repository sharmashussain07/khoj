FROM node:24-slim AS ui
WORKDIR /ui
COPY frontend/ .
RUN npm ci && npm run build
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ backend/
COPY migrations/ migrations/
COPY alembic.ini .
COPY --from=ui /ui/dist frontend/dist
CMD ["sh","-c","alembic upgrade head && uvicorn backend.main:app --host 0.0.0.0"]
