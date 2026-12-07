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

The block above configures the Hugging Face Space this folder is deployed to (see
`.github/workflows/deploy-backend.yml`).

## Run locally

```
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
.venv/Scripts/python -m uvicorn app.main:app --reload --port 8000
```

Without `AIEDA_DATABASE_URL`, data is kept in `var/` (a JSON store and uploaded files).

## Hosted settings (Space secrets / variables)

| Name | Purpose |
| --- | --- |
| `AIEDA_DATABASE_URL` | Postgres URL (e.g. a free Neon database). Keeps accounts, records and uploaded files across restarts. **Secret.** |
| `AIEDA_AI_PROVIDER` | `gemini`, `openrouter` or `none`. |
| `AIEDA_GEMINI_API_KEY` | Google Gemini key when the provider is `gemini`. **Secret.** |

## Tests

```
.venv/Scripts/python -m pytest              # JSON store
AIEDA_TEST_SQL=1 .venv/Scripts/python -m pytest   # database backends, on SQLite
```
