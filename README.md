# AI Engineering Design Assistant

A web platform for uploading CAD models and reviewing them for
manufacturability, cost and structural considerations.

> **Capstone prototype.** This is an educational project providing preliminary
> design assistance. It is not certified engineering software and does not
> replace professional CAD/CAE tools or qualified engineering review.

## Current status: Goals 1 to 7 complete

| Goal | Scope | Status |
|------|-------|--------|
| 1 | Web platform, upload workflow, analysis interface | **Built** |
| 2 | OCCT CAD processing and geometry extraction | **Built** |
| 3 | AI design review agent | **Built** |
| 4 | Manufacturing cost estimation | **Built** |
| 5 | Interactive 3D viewer with issue highlighting | **Built** |
| 6 | Professional engineering reports | **Built** |
| 7 | Validation against reference components | **Built**: see [validation/](validation/README.md) |
| 8 | Deployment | Planned |

Measurements come from the CAD kernel, findings from rules checked against
process limits, and the AI only interprets those measured results. The
application never fabricates measurements or results. See
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for how each goal is built.

## Stack

- **Frontend** — Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS v4
- **Backend** — FastAPI, Pydantic v2, Python 3.12
- **CAD** — Open CASCADE Technology (OCCT) via OCP; React Three Fiber viewer
- **Planned** — PostgreSQL for persistence

## Running locally

Two processes. Start the backend first.

### Backend (port 8000)

```bash
cd backend
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt   # Windows
# source .venv/bin/activate && pip install -r requirements.txt  # macOS/Linux
.venv/Scripts/python.exe -m uvicorn app.main:app --reload --port 8000
```

API docs: <http://localhost:8000/docs>

### Frontend (port 3000)

```bash
cd frontend
npm install
npm run dev
```

Application: <http://localhost:3000>

The frontend reads `NEXT_PUBLIC_API_BASE_URL` (see `frontend/.env.example`);
it defaults to `http://localhost:8000`.

### Tests

```bash
cd backend && .venv/Scripts/python.exe -m pytest
```

```bash
cd frontend && npm run lint && npm run build
```

## Repository layout

```
backend/
  app/
    api/routes/     upload, analysis and system endpoints
    core/           configuration and error handling
    models/         domain entities and enums
    repositories/   persistence (JSON now, PostgreSQL later)
    schemas/        API request/response shapes
    services/
      cad/          CadProcessor interface + OCCT integration point
      analysis/     Analyzer registry (one entry per module)
      costing/      cost estimation seam + material catalog
      ai/           design review agent seam
      reports/      report generation seam
      storage/      binary storage (local disk now, S3/Supabase later)
  tests/
frontend/
  app/(app)/        dashboard, upload, analysis, history, settings
  components/       layout, ui, upload, analysis, dashboard
  hooks/            capability + upload state
  lib/              typed API client, formatting
  types/            wire types mirroring the backend schemas
docs/
  ARCHITECTURE.md   design decisions and how Goals 2-8 plug in
```

## Documentation

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the extension points that
Goals 2–8 attach to, and the reasoning behind the main decisions.
