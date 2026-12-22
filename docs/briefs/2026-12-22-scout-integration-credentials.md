# Scout brief — Procore & Autodesk credentials onboarding checklist (leanConstruction)

We have a working OAuth integrations API for leanConstruction (leanaiconstruction.com) that
reports providers as "needs_credentials". Fly must register apps with the vendors to get
client id + secret. Produce an exact, current, source-cited checklist for both.

## What the code expects
Env vars (must appear verbatim in the report):
- PROCORE_CLIENT_ID, PROCORE_CLIENT_SECRET
- AUTODESK_CLIENT_ID, AUTODESK_CLIENT_SECRET
Redirect URIs the backend will send (verify against the vendor docs that these are acceptable):
- https://leanaiconstruction.com/api/v1/integrations/procore/callback
- https://leanaiconstruction.com/api/v1/integrations/autodesk/callback
Also note whether the backend reads any extra env (e.g. INTEGRATIONS_PUBLIC_BASE_URL for the
redirect base) and what it should be set to in production.

## Deliverables
For EACH of Procore and Autodesk (Autodesk Construction Cloud / BIM 360 via APS):
1. Where to register an app (exact portal URL), current (2025-2026) steps, who can register
   (company admin requirement?), and whether a paid account/sandbox is needed to get credentials.
2. Whether a sandbox/test project is available, and cost/timeline to get real access.
3. The exact OAuth flow the vendor supports (auth code?), consent/token URLs, and the
   scopes needed to list companies + projects and read project data.
4. Any gotcha: e.g. redirect URI must be exact, https only, admin approval required,
   app review, regional data residency, scope names change.
5. Estimated time from "Fly sits down" to "PROCORE_CLIENT_ID filled in .env".

## Output
Write to /root/leanconstruction/docs/integration-credentials-checklist.md, cite source URLs.
Keep it under 150 lines, no fluff, no invented numbers — if a fact is unknown say so.

Constraints: this is a research brief, do not modify any code, env, or deploy anything.
Do NOT contact anyone or create accounts.
