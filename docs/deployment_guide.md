# Deployment Guide

## 1. Local Development (Two Terminals)
- **Terminal 1 (FastAPI Backend on `:8000`)**:
  ```bash
  source .venv/bin/activate
  uvicorn farmprice.serve.api:app --host 127.0.0.1 --port 8000
  ```
- **Terminal 2 (Next.js Frontend on `:3000`)**:
  ```bash
  cd frontend
  npm install
  npm run dev
  ```
  Open `http://localhost:3000`. *(Both servers must run simultaneously so Next.js `/api/v1/*` rewrites reach FastAPI on `:8000`.)*

## 2. Production Frontend Build
```bash
cd frontend
rm -rf .next
npm run typecheck && npm test && npm run build
```

## 3. Docker Compose Deployment (PostgreSQL + API + Worker)
1. Copy `.env.example` to `.env` and configure strong values for `DATABASE_URL`, `FARMPRICE_JWT_SECRET`, `FARMPRICE_API_KEY`, and `FARMPRICE_REQUIRE_AUTH=true`.
2. Start services:
   ```bash
   docker compose up -d --build
   ```
3. Verify health:
   ```bash
   curl http://127.0.0.1:8000/health/database
   curl http://127.0.0.1:8000/health/model
   ```
   *(Note: Docker Compose execution was not tested in the local sandbox where `docker` is not installed; verify in staging before public launch.)*
