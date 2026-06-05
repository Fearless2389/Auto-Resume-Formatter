# Claude / agent notes for this repo

Project location: `C:\Users\ruthv\OneDrive\Desktop\Projects\resume-formatter`. OneDrive-synced — exclude `.venv/`, `node_modules/`, and `backend/storage/` from sync to avoid lock storms. The backend's `app.services.storage.safe_write_bytes` retries on Windows error 32, but persistent failures mean the exclusion isn't in place.

## Build state

Backend M1–M13 complete; frontend M14–M17 + final polish M18 pending. See `docs/README.md` for the user-facing summary and `C:\Users\ruthv\.claude\plans\build-a-full-stack-application-snuggly-moon.md` for the full plan.

## How to run things

```sh
cd backend
uv sync                              # install
uv run alembic upgrade head          # migrate (needs Postgres up)
uv run uvicorn app.main:app --reload # dev server
uv run pytest tests/unit -q          # 44 tests, ~2s
```

Postgres + Ollama need to be running for end-to-end requests. Tests don't require them — Ollama integration uses MockTransport, and live-Ollama smoke tests auto-skip.

## Key architectural decisions

- **AI provider**: Ollama only (free constraint). `LLMClient` abstraction so a cloud provider can slot in later. Module-level `asyncio.Semaphore(1)` serializes calls — single 8GB GPU has no headroom for parallel inference.
- **Template fidelity path**: docxtpl placeholders inserted into a prepped DOCX. Generation never re-authors the document — it fills named slots, so fonts/spacing/margins are preserved by definition.
- **Anti-hallucination is enforced, not requested**: `HallucinationChecker` diffs named entities in rendered output against source `parsed_data`. Drift fails the resume with a structured report.
- **Background jobs**: FastAPI `BackgroundTasks` (no Celery/Redis for MVP). Stuck-job recovery on lifespan startup marks transient `running`/`parsing`/`analyzing`/`rendering` rows as `failed`.
- **Template lock**: `template.locked_by_batch_id` blocks `POST /confirm` (409) while a batch is mid-flight. Released in the batch's `finally` and by startup recovery.

## Code conventions

- Async everywhere (FastAPI, SQLAlchemy 2.0 async, asyncpg, httpx).
- Pydantic v2 models for both request/response and JSONB shapes.
- Typed errors (e.g. `FileValidationError` with a stable `code` field) bubble up to routers; routers translate them into 4xx with `{code, message}` bodies.
- Tests in `tests/unit/` mirror the service folder names. `tests/integration/edge_cases/` is the home for the M18 edge-case suite.

## Things to NOT touch without thinking

- `app.services.startup_recovery` — every model that has transient states registers a recovery callback. Removing one risks orphaning rows on restart.
- The `asyncio.Semaphore(1)` inside `ollama_client.py` is global on purpose. Removing it on an 8GB GPU will OOM under any concurrent load.
- `safe_write_bytes` — every storage write goes through it. Skipping it on Windows risks `WinError 32` failures when OneDrive is mid-sync.

## Migrations

Three Alembic migrations exist:
1. `0001_employee` — employee table
2. `0002_client_template` — client + template tables
3. `0003_batch_generated` — batch_job + generated_resume tables

Always create new migrations by hand (we don't autogenerate against a live DB). Match the column types and indexes from the SQLAlchemy model exactly.

## What changes when you add a new state with transient values

If you add a column whose value can be `running`/`parsing`/`pending` mid-task, register a recovery callback in `app.services.startup_recovery` so server restarts don't orphan rows. Pattern is in `app/models/employee.py`, `template.py`, `batch_job.py`.
