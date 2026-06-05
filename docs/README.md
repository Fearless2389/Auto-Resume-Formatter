# Resume Formatter

Automatically reformats employee resumes into client-provided DOCX templates using a local LLM (Ollama). MERN-adjacent stack — FastAPI + Postgres + React.

Milestones 1–17 of 18 are complete (full backend + full frontend). Only M18 (dedicated edge-case integration test suite + final smoke + extra polish) remains.

## What works today

**Backend (M1–M13):**

- Client CRUD with configurable output-filename patterns.
- Employee resume upload (PDF or DOCX), background parsing into structured JSON via Ollama.
- Client template upload (DOCX only), automatic structural analysis with warnings for macros / comments / track-changes / multi-column / embedded charts.
- LLM-driven placeholder schema suggester, editable schema, confirm flow that produces a prepped DOCX with Jinja markers.
- Batch generation: pick N employees + 1 template → produce N DOCX outputs → optional PDF → ZIP download.
- Single-resume regenerate with optional reviewer note.
- Anti-hallucination diff check on every generated resume.
- Retention cleanup: outputs auto-deleted after `GENERATED_RETENTION_DAYS`.
- Edge cases: file validation, password-protected files, scanned/empty PDFs, duplicate uploads, OneDrive sync retries, stuck-job recovery on restart, template lock during active batch, disk-space pre-check, Ollama timeouts, LibreOffice failures, filename sanitization + collision, idempotent batch creation.

**Frontend (M14–M17):**

- React 19 + Vite + TypeScript + Tailwind v4 + TanStack Query + React Router.
- Pages: Clients, Employees, Templates, Template Prep, Batch Builder, Batch Status.
- Live status polling on parsing/analyzing/running rows.
- File-drop uploads (PDF + DOCX) with duplicate-detection toast.
- Template prep UI: editable placeholder table (name / type / paragraph index / max chars / max items), warning banner, missing-field policy selector.
- Batch builder with multi-select employees + ready-template picker + PDF toggle.
- Batch status: progress bar, per-resume rows with DOCX/PDF download + regenerate-with-note flow.

44 backend unit tests pass; integration smoke against live Ollama auto-skips when Ollama isn't running. Frontend production build clean (135 KB gzipped JS).

## Prerequisites

Install before you can run the backend end-to-end:

1. **Python 3.13** — already on this machine (3.14 also installed; `uv` will use 3.13).
2. **uv** — modern Python project tool; already installed.
3. **PostgreSQL 16** — install from <https://www.postgresql.org/download/windows/>. After install:
   ```sh
   psql -U postgres -c "CREATE DATABASE resume_formatter;"
   ```
4. **Ollama** — <https://ollama.com/download/windows>. After install:
   ```sh
   ollama pull llama3.1:8b-instruct-q4_K_M
   ollama serve   # or just open the Ollama app; it auto-runs as a service
   ```
   If the 8B model is too slow on your GPU, fall back to: `ollama pull qwen2.5:7b-instruct-q4_K_M` and set `OLLAMA_MODEL` in `.env`.
5. **LibreOffice (optional, only for PDF output)** — <https://www.libreoffice.org/download/download/>. Default Windows install path: `C:\Program Files\LibreOffice\program\soffice.exe`. Set `LIBREOFFICE_PATH` in `.env` to that exact path. DOCX outputs work fine without LibreOffice; only PDF conversion needs it.
6. **Node 20+** for the frontend (when M14+ ships). Already installed.

## OneDrive note (important)

The project lives under `C:\Users\ruthv\OneDrive\Desktop\Projects\resume-formatter`. OneDrive synchronization causes file-lock storms on `.venv/` and `node_modules/` and on large generated outputs. Before installing dependencies:

```powershell
# Mark these locally-only + exclude from sync:
attrib +p -u "C:\Users\ruthv\OneDrive\Desktop\Projects\resume-formatter\backend\.venv"
attrib +p -u "C:\Users\ruthv\OneDrive\Desktop\Projects\resume-formatter\backend\storage"
attrib +p -u "C:\Users\ruthv\OneDrive\Desktop\Projects\resume-formatter\frontend\node_modules"
```

The backend's `storage.safe_write_bytes` retries on Windows error 32 (sharing violation) automatically, but persistent failures mean the exclusion didn't take.

## Backend setup

```sh
cd backend
cp .env.example .env
# Edit .env: set DATABASE_URL, LIBREOFFICE_PATH, OLLAMA_MODEL if non-default.

uv sync                              # install deps
uv run alembic upgrade head          # create database tables
uv run uvicorn app.main:app --reload # start dev server on http://localhost:8000
```

Visit <http://localhost:8000/docs> for interactive API docs.

## Frontend setup

```sh
cd frontend
npm install
npm run dev        # http://localhost:5173 (proxies /api to localhost:8000)
```

Production build: `npm run build` → `frontend/dist/`.

Run both servers concurrently for the full app. The Vite dev server proxies `/api/*` to the FastAPI backend, so the frontend uses relative paths and no CORS gymnastics are needed in dev.

## Quick smoke test (after Ollama + Postgres are running)

```sh
# 1. Create a client
curl -X POST http://localhost:8000/api/clients \
  -H "Content-Type: application/json" \
  -d '{"name": "Acme Corp"}'

# 2. Upload an employee resume (replace path)
curl -X POST http://localhost:8000/api/employees \
  -F "file=@/path/to/jane-doe-resume.pdf"

# 3. Upload a client template
curl -X POST http://localhost:8000/api/templates \
  -F "file=@/path/to/acme-template.docx" \
  -F "client_id=<UUID-from-step-1>" \
  -F "name=Standard Acme Resume"

# 4. Inspect template status (wait for 'awaiting_confirmation')
curl http://localhost:8000/api/templates/<UUID-from-step-3>

# 5. Confirm placeholders (use suggested_schema as a starting point)
curl -X POST http://localhost:8000/api/templates/<UUID>/confirm \
  -H "Content-Type: application/json" \
  -d '{"placeholder_schema": { ... }, "missing_field_policy": "dash"}'

# 6. Generate a batch
curl -X POST http://localhost:8000/api/batches \
  -H "Content-Type: application/json" \
  -d '{"template_id": "<UUID>", "employee_ids": ["<UUID>"], "generate_pdf": false}'

# 7. Poll status, then download
curl http://localhost:8000/api/batches/<UUID>
curl -o batch.zip http://localhost:8000/api/batches/<UUID>/download
```

## Architecture (current)

```
backend/app/
├── config.py             # Pydantic Settings (env-driven)
├── db.py                 # async engine + session dep + Base
├── main.py               # FastAPI app + lifespan
├── models/
│   ├── client.py
│   ├── employee.py
│   ├── template.py
│   ├── batch_job.py
│   └── generated_resume.py
├── schemas/              # Pydantic request/response shapes
├── routers/
│   ├── health.py         # /api/health[, /db, /recovery]
│   ├── clients.py        # /api/clients
│   ├── employees.py      # /api/employees
│   ├── templates.py      # /api/templates (incl. confirm)
│   ├── batches.py        # /api/batches (incl. download zip)
│   └── generated.py      # /api/generated (download docx/pdf, regenerate)
├── services/
│   ├── ai/               # LLMClient + OllamaClient (Semaphore(1), 60s timeout)
│   ├── resume_parser/    # pdf + docx text extraction
│   ├── template_engine/  # analyzer, placeholder_suggester, renderer
│   ├── file_validator.py # extension + magic bytes + size + password detection
│   ├── duplicate_checker.py
│   ├── content_mapper.py # employee × placeholder_schema → context dict
│   ├── hallucination_check.py
│   ├── filename_renderer.py
│   ├── pdf_converter.py  # LibreOffice headless
│   ├── batch_orchestrator.py
│   ├── cleanup.py        # retention purge
│   ├── startup_recovery.py
│   └── storage.py        # safe_write_bytes + helpers
└── tasks/                # functions invoked by FastAPI BackgroundTasks
```

## Tests

```sh
cd backend
uv run pytest tests/unit            # 44 unit tests, ~2s
uv run pytest tests/integration     # smoke against live Ollama (auto-skips if not running)
```

## Configuration reference (`.env`)

| Var | Default | Notes |
|---|---|---|
| `DATABASE_URL` | `postgresql+asyncpg://postgres:postgres@localhost:5432/resume_formatter` | asyncpg driver required |
| `MAX_UPLOAD_BYTES` | `10485760` (10 MB) | per-file upload cap |
| `OLLAMA_URL` | `http://localhost:11434` | |
| `OLLAMA_MODEL` | `llama3.1:8b-instruct-q4_K_M` | swap to `qwen2.5:7b-instruct-q4_K_M` if needed |
| `OLLAMA_TIMEOUT_SECONDS` | `60.0` | per-call cap, surfaced as `LLMUnavailableError` |
| `LIBREOFFICE_PATH` | `soffice` | use the absolute Windows path: `C:\Program Files\LibreOffice\program\soffice.exe` |
| `LIBREOFFICE_TIMEOUT_SECONDS` | `30.0` | |
| `GENERATED_RETENTION_DAYS` | `30` | set to `0` to disable cleanup |
| `CLEANUP_INTERVAL_SECONDS` | `86400` | once per day |
| `CORS_ORIGINS` | `["http://localhost:5173"]` | JSON list |

## What's still to do (M18)

Dedicated edge-case integration test suite under `backend/tests/integration/edge_cases/` — one test per row of the edge-cases table from the plan, asserting the right HTTP status + DB state. Most underlying behaviors already exist and have unit-test coverage; M18 adds the end-to-end exercise against a live DB. Plus a final end-to-end smoke against the running app and any cosmetic polish discovered during live testing.

See `C:\Users\ruthv\.claude\plans\build-a-full-stack-application-snuggly-moon.md` for the full plan.
