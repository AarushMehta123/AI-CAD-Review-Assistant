---
title: AI CAD Review API
emoji: 📐
colorFrom: blue
colorTo: yellow
sdk: docker
app_port: 7860
pinned: false
---

# AI Engineering Design Assistant: API

FastAPI backend: CAD upload, Open CASCADE geometry extraction, design-for-manufacturing
checks, cost estimation, AI interpretation and PDF reports. The website lives in
`../frontend` and reaches this API through its `/api` proxy.

This folder is a Docker image. It is deployed as its own Vercel project with the
Container runtime (root directory `backend`, framework preset "Container"); the
server listens on `$PORT`. The block above configures the alternative Hugging
Face Space (see `.github/workflows/deploy-backend.yml`).

## Run locally

```
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
.venv/Scripts/python -m uvicorn app.main:app --reload --port 8000
```

Without `AIEDA_DATABASE_URL`, data is kept in `var/` (a JSON store and uploaded files).

## Hosted settings (environment variables)

| Name | Purpose |
| --- | --- |
| `AIEDA_DATABASE_URL` | Postgres URL. Keeps accounts, records and uploaded files across restarts. `DATABASE_URL` / `POSTGRES_URL` (set by a Neon or Supabase database connected through the Vercel Marketplace) are read too. **Secret.** |

## AI interpretation

The written interpretation uses NVIDIA Nemotron 3 Ultra (free) through OpenRouter.
The hosted site sets no shared key: each visitor adds their own free OpenRouter key
in Settings. It stays in their browser and is sent only with analysis requests.
Setting `AIEDA_OPENAI_API_KEY` would instead give every visitor a shared,
rate-limited key.

## Tests

```
.venv/Scripts/python -m pytest              # JSON store
AIEDA_TEST_SQL=1 .venv/Scripts/python -m pytest   # database backends, on SQLite
```
