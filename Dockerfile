# Stage 1: Build React + Vite + TypeScript frontend
FROM node:22-slim AS frontend-builder

WORKDIR /app/frontend

COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci

COPY frontend/ ./

# Empty VITE_API_BASE_URL forces same-origin relative API requests (/api/*, /health)
ENV VITE_API_BASE_URL=""
RUN npm run build

# Stage 2: FastAPI backend serving both API and built React SPA
FROM python:3.12-slim AS runtime

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    FRONTEND_DIST_DIR=/app/backend/static \
    TRUST_PROXY=true \
    LLM_ENABLED=true \
    GROQ_MODEL=openai/gpt-oss-20b \
    GEMINI_MODEL=gemini-3.6-flash \
    GEMINI_FALLBACK_MODEL=gemini-3.8-flash

COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

COPY backend/app ./backend/app
COPY backend/pytest.ini ./backend/pytest.ini
COPY --from=frontend-builder /app/frontend/dist ./backend/static

EXPOSE 8000

CMD ["sh", "-c", "uvicorn app.main:app --app-dir /app/backend --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers"]
