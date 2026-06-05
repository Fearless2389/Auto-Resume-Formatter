# Getting started — install to first generated resume

End-to-end walkthrough that takes a fresh Windows 11 machine to a working app and your first AI-generated resume. Estimated time: ~45 minutes (most of it spent waiting for downloads).

> Project location: `C:\Users\ruthv\OneDrive\Desktop\Projects\resume-formatter`. Every command below assumes you're inside that folder unless otherwise noted.

---

## Checklist of what we'll install

You probably already have ✅ items.

- [x] **Git** — `git --version` → 2.50+
- [x] **Python 3.13** — `python --version` → 3.13.x (3.14.0 is also installed; `uv` will pick 3.13)
- [x] **uv** — `uv --version` → 0.7.x+
- [x] **Node 20+** — `node --version` → v20+
- [ ] **PostgreSQL 16** — *not installed*
- [ ] **Ollama** — *not installed*
- [ ] **LibreOffice** *(optional, only for PDF output)* — *not installed*

If any of the ✅ ones aren't actually there, install them from their official sites first.

---

## Step 1 — Install PostgreSQL 16

1. Download the Windows installer: <https://www.postgresql.org/download/windows/> → "Download the installer" → pick PostgreSQL 16.x.
2. Run the installer. Defaults are fine. **Remember the password** you set for the `postgres` superuser — you'll need it in the next step. Port `5432` is the default; keep it.
3. When the installer finishes, you can decline the "Stack Builder" prompt.
4. Verify by opening a new terminal (so PATH refreshes) and running:
   ```bash
   psql --version
   ```
   You should see `psql (PostgreSQL) 16.x`. If `psql` isn't found, add `C:\Program Files\PostgreSQL\16\bin` to your PATH and reopen the terminal.

### Create the application database

```bash
psql -U postgres -c "CREATE DATABASE resume_formatter;"
```

You'll be prompted for the password from step 2. Successful output: `CREATE DATABASE`.

---

## Step 2 — Install Ollama and pull the model

1. Download from <https://ollama.com/download/windows> and run the installer.
2. After install, Ollama runs as a background service. Verify by opening a terminal and running:
   ```bash
   ollama --version
   ```
3. Pull the model the app uses (~4.7 GB download — this is the long step):
   ```bash
   ollama pull llama3.1:8b-instruct-q4_K_M
   ```
4. Quick sanity check that the model loads:
   ```bash
   ollama run llama3.1:8b-instruct-q4_K_M "say hi in one word"
   ```
   Wait a few seconds — the model has to load into VRAM the first time. You should get a one-word reply. Type `/bye` to exit the chat.
5. Confirm the API is reachable:
   ```bash
   curl http://localhost:11434/api/tags
   ```
   Should return a JSON list including the model you just pulled.

**Fallback model** (if 8B is too slow on your GPU): `ollama pull qwen2.5:7b-instruct-q4_K_M` and set `OLLAMA_MODEL` accordingly in `backend/.env`.

---

## Step 3 *(optional)* — Install LibreOffice (only needed for PDF output)

DOCX output works without LibreOffice. Skip this step if you don't need PDF.

1. Download from <https://www.libreoffice.org/download/download/> → "LibreOffice Still" (the stable track).
2. Default install path is `C:\Program Files\LibreOffice\program\soffice.exe`. Remember it — you'll point the backend at this path via `.env`.
3. Verify:
   ```bash
   "C:\Program Files\LibreOffice\program\soffice.exe" --version
   ```
   Should print `LibreOffice 25.x.x.x`.

---

## Step 4 — One-time OneDrive exclusions (important on this machine)

The project lives inside a OneDrive-synced folder. OneDrive aggressively re-uploads `.venv/`, `node_modules/`, and the backend's `storage/` directory, which causes file-lock failures during installs and generation. The backend has a retry helper for this, but the right fix is to exclude these from sync.

Open **PowerShell** (not Git Bash) and run:

```powershell
$root = "C:\Users\ruthv\OneDrive\Desktop\Projects\resume-formatter"
attrib +p -u "$root\backend\.venv" 2>$null
attrib +p -u "$root\backend\storage" 2>$null
attrib +p -u "$root\frontend\node_modules" 2>$null
```

The `attrib +p -u` marks each directory as "Always keep on this device" and pinned-locally, preventing OneDrive from syncing them. (Folders don't exist yet — that's fine; the attribute is set when they're created if you run this again later.)

If you still see sync-related write failures during install/run, right-click the directory in File Explorer → "Always keep on this device" → also choose "Free up space" on it. The backend's `safe_write_bytes` will retry transient locks but persistent failures mean OneDrive is fighting you.

---

## Step 5 — Backend install

Open a terminal in the project root.

```bash
cd backend
cp .env.example .env
```

Open `backend/.env` and edit these:

- `DATABASE_URL` — if you set a non-default Postgres password in Step 1, update the password portion. Example:
  ```
  DATABASE_URL=postgresql+asyncpg://postgres:YOUR_PASSWORD@localhost:5432/resume_formatter
  ```
- `LIBREOFFICE_PATH` — if you installed LibreOffice in Step 3, set:
  ```
  LIBREOFFICE_PATH=C:\Program Files\LibreOffice\program\soffice.exe
  ```
  If you skipped LibreOffice, leave this as `soffice` — PDF conversion will fail with a clear error but DOCX generation works fine.
- `OLLAMA_MODEL` — only change if you pulled the Qwen fallback. Otherwise leave the default.

Install Python dependencies (creates `.venv/` automatically):

```bash
uv sync
```

This installs FastAPI, SQLAlchemy, Alembic, pdfplumber, python-docx, docxtpl, httpx, etc.

### Create the database tables

```bash
uv run alembic upgrade head
```

You should see three migrations apply: `0001_employee`, `0002_client_template`, `0003_batch_generated`. If it fails with a connection error, check `DATABASE_URL` in `.env` matches what you set in Step 1.

### Sanity-check the backend without starting the server

```bash
uv run pytest tests/unit -q
```

44 tests should pass in ~2 seconds. This proves all the code wires up correctly even before you hit the database.

### Start the backend dev server

```bash
uv run uvicorn app.main:app --reload
```

You should see Uvicorn listening on `http://127.0.0.1:8000`. Leave this terminal running.

Open <http://localhost:8000/docs> in a browser — that's the auto-generated Swagger UI. You should see endpoints for clients, employees, templates, batches, generated, and health.

Verify the DB connection works:

```bash
curl http://localhost:8000/api/health/db
# → {"status":"ok"}
```

If you see `Connection refused` or similar, Postgres isn't running or `DATABASE_URL` is wrong.

---

## Step 6 — Frontend install

Open a **second** terminal (leave the backend one running).

```bash
cd frontend
npm install
```

This installs React 19, Vite, Tailwind v4, TanStack Query, React Router, etc. Takes ~30 seconds.

### Start the frontend dev server

```bash
npm run dev
```

You should see Vite listening on `http://localhost:5173`. Open it in a browser. The Vite dev server proxies `/api/*` calls to the backend on `:8000`, so the frontend just uses relative paths.

You should see the Resume Formatter app with a nav bar: **Clients**, **Employees**, **Templates**, **Batches**.

---

## Step 7 — First end-to-end test

This is the proof that everything works. You'll create a client, upload an employee resume, upload a template, confirm it, and generate.

### 7.1 Create a client

1. Go to **Clients** in the nav bar.
2. In "New client", enter `Acme Corp` and click **Create client**.
3. You should see a green "Client created" toast and the client appears in the table.

### 7.2 Upload an employee resume

You need a sample resume. If you don't have one, grab any PDF/DOCX resume from your machine — even your own works.

1. Go to **Employees**.
2. Drop a PDF or DOCX resume into the upload area.
3. The row appears with status `pending` → `parsing` → `ready` (or `failed`). This takes ~10–20 seconds because Ollama is parsing the text on first hit.
4. If status is `failed`, expand the error. Common ones:
   - "No readable text found" → the PDF was scanned. Try a text-based PDF.
   - "Ollama call failed" → Ollama isn't running. Check Step 2.

### 7.3 Upload a client template

You need a DOCX resume template. If you don't have one, create a quick one in Word:
- A `Heading 1` styled line that says `Professional Summary` followed by a paragraph of placeholder text.
- A `Heading 1` styled line that says `Technical Skills` followed by a paragraph of placeholder text.
- A `Heading 1` styled line that says `Experience` followed by a paragraph of placeholder text.

Save it as `acme_template.docx`.

1. Go to **Templates**.
2. Select `Acme Corp` from the client dropdown.
3. Enter `Standard Acme Resume` as the template name.
4. Drop the DOCX in.
5. Click **Upload**. Status goes `pending_prep` → `analyzing` → `awaiting_confirmation`. Takes ~15 seconds (Ollama proposes the placeholder schema).

### 7.4 Confirm the template's placeholder schema

1. Click **Confirm** next to the template.
2. The page shows the LLM's suggested placeholders. Each row has a name, type, section label, paragraph index, and overflow caps.
3. Review them; edit names/types/caps if you want.
4. Pick a **missing-field policy** (default `dash (—)` is fine).
5. Click **Confirm & prep template**. You'll be returned to the templates list with the template now `ready`.

### 7.5 Generate a batch

1. Go to **Batches**.
2. Pick `Standard Acme Resume` as the template.
3. Check the employee you uploaded.
4. (Skip the PDF checkbox unless you installed LibreOffice.)
5. Click **Generate**. You're navigated to the batch status page.

### 7.6 Watch progress and download

1. The progress bar updates as each resume renders. For one employee this is ~10–30 seconds (one LLM call per placeholder).
2. When status reaches `completed`, click **Download ZIP** to get the bundle, or **DOCX** on the per-resume row to grab just that file.
3. Open the DOCX. The headings and formatting should match your template; the body content should come from the employee's parsed resume; no facts should be invented (the hallucination check ran).

If you got a downloaded DOCX with your employee's content in the template's layout — you're done. The full pipeline works.

---

## Troubleshooting

### "Connection refused" or `psycopg`/`asyncpg` errors at backend startup
Postgres isn't running. Check Windows Services for `postgresql-x64-16` and start it, or open pgAdmin and start the server.

### Employee parsing hangs at `parsing` forever
- Check that Ollama is running: `curl http://localhost:11434/api/tags`.
- Restart the backend; `StartupRecovery` will mark stuck rows as failed so you can re-parse.

### Template analysis says it's blocked
The template has macros, comments, or track changes. The error message tells you which. Open the DOCX in Word, accept all changes / remove comments / save as a plain `.docx` (not `.docm`), and re-upload.

### Frontend shows CORS or "Network Error"
The backend isn't running, or you opened the production build instead of `npm run dev`. Vite's proxy only works in dev mode.

### Generation says "Hallucination check found unsupported facts"
The LLM made something up that wasn't in the source resume. Look at the failed resume's `hallucination_report` (visible in the batch status UI) — it lists the offending tokens. Usually means the model needed a tighter caps setting or a more explicit prompt. The check is a heuristic; if the flag is a false positive (e.g., "AWS" vs "Amazon Web Services"), regenerate with a note like "use the exact wording from the source resume".

### Filenames look wrong (e.g., `SmithJohn` instead of `JohnSmith`)
The default pattern is `{FirstName}{LastName}_{ClientName}_{YYYYMMDD}`. Edit the client's `default_filename_pattern` in the Clients page. Available tokens: `{FirstName}` `{LastName}` `{ClientName}` `{YYYYMMDD}` `{YYYY}` `{MM}` `{DD}`.

### LibreOffice errors when generating PDFs
Verify the path in `.env` is exactly right. Test by hand:
```bash
"C:\Program Files\LibreOffice\program\soffice.exe" --headless --convert-to pdf --outdir . sample.docx
```
If that works on the command line but the app says "LibreOffice not found", restart the backend so it re-reads `.env`.

### Postgres password forgotten
Reinstall PostgreSQL or use pgAdmin to reset the `postgres` user's password. Then update `DATABASE_URL` in `backend/.env`.

### Disk fills up
Generated outputs are auto-deleted after `GENERATED_RETENTION_DAYS` (default 30). To purge immediately: set `GENERATED_RETENTION_DAYS=0` in `.env`, restart the backend (cleanup runs on startup), then change it back.

---

## After it's working

- **Hot reload**: both the backend (`--reload` flag) and the frontend (Vite HMR) auto-reload on file changes. You can iterate on the code without restarting either server.
- **Inspect data**: `psql -U postgres -d resume_formatter` then `\dt` to list tables, `SELECT id, name, parse_status FROM employee;` etc.
- **Run tests**: `cd backend && uv run pytest -v` (44 unit tests + 1 Ollama smoke that runs only if Ollama is up).
- **Read the plan**: `C:\Users\ruthv\.claude\plans\build-a-full-stack-application-snuggly-moon.md` has the full design and what's deferred to v2.
- **Architecture notes**: `docs/CLAUDE.md` for the future-self briefing.
