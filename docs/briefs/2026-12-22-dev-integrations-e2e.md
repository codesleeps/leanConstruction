# Dev brief — live E2E verification of the integrations UI (leanConstruction)

Repo: /root/leanconstruction (branch main, HEAD 313dfd3). Backend = docker container
`leanconstruction-backend-1` (:8000). Website = container `leanconstruction-website-1`
(:3001, behind nginx). Live site: https://leanaiconstruction.com

## Context
An integrations layer was just shipped:
- API under /api/v1/integrations: GET /catalog, GET /connections, GET /{provider}/authorize,
  GET /{provider}/callback, GET /{provider}/projects, POST /{provider}/sync,
  DELETE /connections/{provider}.
- Frontend page: website/src/app/dashboard/integrations/page.tsx (client component) linked
  from the dashboard header (website/src/app/dashboard/page.tsx) as an "Integrations" button.
- Catalog returns 3 providers (procore, autodesk, plangrid) all status "needs_credentials",
  configured false, with missing_env lists. No vendor credentials exist yet, so no real
  OAuth connect can complete.
- Backend suite is green: 16 passed (docker exec leanconstruction-backend-1 python -m pytest
  tests/ -q -p no:cacheprovider --no-cov).

## Task
Prove the page works in a real browser against the LIVE site, and fix it if it does not.

1. Create a throwaway user via the live API (POST https://leanaiconstruction.com/api/v1/auth/signup
   — inspect backend/app/api/auth.py for the exact payload and required fields) with an email like
   dev-e2e+<ts>@example.com.
2. In a real browser: log in at https://leanaiconstruction.com/login, land on /dashboard, confirm
   the header has an "Integrations" link, click it, land on /dashboard/integrations.
3. Record: HTTP status of the page, the rendered provider cards (exact names/status strings),
   whether each shows a disabled/blocked connect state rather than a dead Connect button,
   any console errors or failed network requests (list URL + status for any 4xx/5xx).
   Take a screenshot of the rendered page.
4. If anything is broken (404, blank page, JS error, mis-rendered statuses, invisible link),
   fix it in website/ (or backend/ if the contract is wrong), rebuild
   (`docker compose build website && docker compose up -d website`) and re-verify.
   Commit and push to main with a clear message.
5. Query the "connections" GET endpoint with that user's bearer token and confirm it returns an
   empty list (not an error) for a fresh user.
6. Delete the throwaway user row from Postgres (docker exec leanconstruction-db-1 psql -U postgres
   -d leandb) so no test account is left on the live DB. Confirm row count 0 after.

## Constraints
- Do NOT touch any other project. leanConstruction only.
- Do NOT add vendor credentials or fake any provider as configured.
- Do NOT weaken auth or skip login checks.
- Do NOT run any trading or cron commands.
- Never write tokens/secrets into repo files, logs you commit, or summaries.

## Report
Return: exact commands run, live status codes, screenshot absolute path, any commit SHA pushed,
and anything still unverified. State plainly if something is broken and unfixed.
