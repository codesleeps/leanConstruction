# Dev brief — CSV/Excel programme import (leanaiconstruction only)

Repo: /root/leanconstruction (branch main). Site: https://leanaiconstruction.com.
Backend FastAPI in backend/ (container leanconstruction-backend-1, :8000), frontend Next.js in website/ (container leanconstruction-website-1, :3001, nginx). Compose files at repo root; the RUNNING stack is docker-compose.yml (backend has bind mount ./backend:/app and env_file ./backend/.env; after code edits `docker restart leanconstruction-backend-1`; after website edits rebuild website image as you did for the header fix).

Goal: let a signed-in user upload a construction programme as CSV or XLSX and see it become real Project + Task rows. Zero vendor dependency. Honest: imported data is the user's own file — label it as such, no fake "synced from Procore".

## Scope
Backend, new module `backend/app/api/imports.py` (+ service code `backend/app/services/programme_import.py`), mounted with prefix `/api/v1`:
- `POST /api/v1/import/programme` — multipart form: `file` (required), `project_name` (optional; default = file stem), `mode` (`replace` default | `append`). Auth required (same bearer/token dependency as the other authenticated routes in app/api/integrations.py / app/api/auth.py — reuse it, do not invent a new scheme).
  - Accept `.csv`, `.xlsx`, `.xlsm`. Reject others with 400 and a clear message. Max 5 MB and max 5000 data rows (413/400).
  - Header mapping is case/space-insensitive; accept synonyms:
    - name: `name`, `task`, `task name`, `activity`, `activity name`, `description` (only if no name column)
    - start: `start`, `start date`, `begin`, `planned start`
    - end: `end`, `finish`, `end date`, `finish date`, `planned end`
    - progress: `progress`, `% complete`, `complete`, `percent complete` (accept `45`, `45%`, `0.45` -> normalise to 0–100)
    - status: `status` (map pending/not started, in progress/in_progress/active, complete/completed/done)
    - priority: `priority` (low/medium/high; default medium)
    - est_hours: `estimated hours`, `est hours`, `hours`, `duration (days)` ONLY if header says hours; ignore duration if it is in days unless you convert cleanly with a note — do NOT guess
    - notes: `notes`, `wbs`, `wbs code`, `description` (when a name column exists)
  - Dates: accept ISO `YYYY-MM-DD`, `DD/MM/YYYY`, `DD-MM-YYYY`, and real Excel date cells (openpyxl). Unparseable dates -> leave null and record a row warning, do not fail the file.
  - Rows with no resolvable name are skipped and reported. Missing start/end is allowed (warning).
  - Project: find `Project.name == project_name` for the current user (`owner_id == user.id`); create if absent (status active, start/end from min start / max end across rows when available). `replace` deletes that project's existing Task rows first (other users' projects untouched); `append` adds. Return JSON: `{project_id, project_name, mode, rows_read, tasks_created, tasks_deleted, skipped:[{row, reason}], warnings:[{row, field, reason}]}`.
- Schema: Task has no date/progress columns today. Add nullable `start_date` (Date), `end_date` (Date), `progress` (Float) to `Task` in backend/app/models.py. `Base.metadata.create_all` does not ALTER existing tables — add a small idempotent helper (inspect columns; ALTER TABLE ADD COLUMN for any missing) called from run_startup() in backend/app/startup.py so it works on Postgres prod and SQLite tests.
- `GET /api/v1/projects` (auth) — list the current user's projects with task counts and min start / max end.
- `GET /api/v1/projects/{project_id}/tasks` (auth, owner-scoped, 404 if not owner) — tasks ordered by start_date nulls last, then id.
- Never log file contents; never write uploads to disk (parse in memory). No credentials touched.

Frontend: `website/src/app/dashboard/import/page.tsx` (client component) + a link/button from the dashboard header next to Integrations:
- File input + optional project name + replace/append toggle, Submit, then render the result counts and any skipped/warnings table. Show the user's projects list with task counts from `GET /api/v1/projects`. Use the same API base/auth pattern as `website/src/app/dashboard/integrations/page.tsx`.
- Copy must stay honest: "Import your own programme file (CSV or Excel)". No claim of vendor sync.

Dependencies: add `openpyxl` to backend/requirements.txt; rebuild backend image if you install it into the image (a pip install inside the container is not durable).
Tests (backend/tests/test_programme_import.py): CSV happy path (names, dates, progress, status mapping), XLSX happy path (real Excel dates), reject wrong extension, reject >max rows or too-large file, auth required (401/403 without token), owner scoping (other user's project 404 / not listed), replace vs append, progress normalisation (`45%` and `0.45` -> 45).
Run the full suite: `cd /root/leanconstruction && docker exec leanconstruction-backend-1 python -m pytest tests/ -q -p no:cacheprovider --no-cov` then `rm -f backend/test.db backend/test_integrations.db`. Must be all green (17 currently pass — none may regress).
Then verify live: rebuild/restart what you changed, `curl -s -o /dev/null -w '%{http_code}' https://leanaiconstruction.com/api/v1/projects` (expect 401/403 unauthenticated, not 404/500) and open /dashboard/import in a real browser after signing up a throwaway user (delete the user from Postgres afterwards, as you did for the integrations E2E), upload a small CSV via the UI, screenshot the imported result, and report the rendered counts.
Commit in one or a few clear commits and push to origin main. Report: files changed, test summary line, live status codes, screenshot path, commit SHAs. Do not touch backend/app/api/integrations.py, backend/app/integrations/*, or the integrations page.
