# Procore & Autodesk (APS) — Integration Credentials Onboarding Checklist

Prepared 2026-12-22 by Scout. Vendor docs read 2026-12-22. No accounts created, no vendor contacted.
Confidence: High = primary vendor doc; Medium = secondary/inference (labelled).

## 0. What the backend expects (verified in code)

Env vars (verbatim, `backend/app/integrations/oauth.py:49-76`):
- `PROCORE_CLIENT_ID`, `PROCORE_CLIENT_SECRET`
- `AUTODESK_CLIENT_ID`, `AUTODESK_CLIENT_SECRET`

Extra env the backend reads: `INTEGRATIONS_PUBLIC_BASE_URL` (`backend/app/api/integrations.py:60-62`). The redirect URI is built as `{base}/integrations/{provider}/callback` — not `{base}/api/v1/...`.
- Production must set `INTEGRATIONS_PUBLIC_BASE_URL=https://leanaiconstruction.com/api/v1` to yield the two URIs:
  `https://leanaiconstruction.com/api/v1/integrations/procore/callback` and
  `https://leanaiconstruction.com/api/v1/integrations/autodesk/callback`.
- If unset, the fallback is `request.base_url`; `docker-compose.prod.yml:39` runs uvicorn without `--proxy-headers`, so the base can resolve to `http://<host>/` — wrong scheme and wrong path. Both vendors reject that. Set the env var.
- `backend/.env` has `PROCORE_CLIENT_ID/SECRET` keys (placeholders) but no `AUTODESK_*` and no base URL. `backend/.env.example` has neither.

Wiring already in code (`oauth.py`, `remote.py`):
- Procore: authorize `https://login.procore.com/oauth/authorize`, token `https://login.procore.com/oauth/token`, client creds in form body, no `scope`, API `https://api.procore.com`.
- Autodesk: authorize `https://developer.api.autodesk.com/authentication/v2/authorize`, token `.../authentication/v2/token`, HTTP Basic, `scope="data:read data:write account:read user:read"`.
- Calls after connect: Procore `GET /rest/v1.0/companies`, `GET /rest/v1.0/projects?company_id=`; Autodesk `GET /project/v1/hubs`, `GET /project/v1/hubs/{hub_id}/projects`.
- Both flip `needs_credentials` → `available` as soon as the two env vars are non-empty (`oauth.py:168-174`). Catalog status needs only credentials; a live connection needs more (below).

## 1. Procore

### 1.1 Register the app
Portal: https://developers.procore.com/developers (My Apps → Create a New App). Dated 2026-12.
1. Sign Up → name, email, password, reCAPTCHA → "Create free account" → verify email. No Procore customer account needed. Free. (https://developers.procore.com/documentation/building-apps-intro, .../new-account)
2. My Apps → Create a New App → name → Create App (accepts API Terms of Use).
3. App → Create Version → Edit Components → **Data Connector → User Level Authentication** → Save Version. Credentials are only generated once a version has a Data Connector component (https://developers.procore.com/documentation/oauth-keys).
4. Credentials tab → **Developer Sandbox OAuth Credentials** → copy Client ID + Client Secret; **Edit** beside Redirect URI to add the callback.
Who can register: anyone with an email — no company admin role, no paid Procore subscription. High confidence.

### 1.2 Sandbox, cost, real access
- Developer Sandbox: Sandboxes tab → ready ~5 min, seeded with project "1234 – Sandbox Test Project"; up to 5 active; cannot be refreshed. Uses `login-sandbox.procore.com` / `sandbox.procore.com` and **separate credentials** (https://developers.procore.com/documentation/content/development-environments). Free: https://developers.procore.com/documentation/new-account.
- Real data needs **production credentials** plus the app **installed in a Procore company** by a **Company Admin** (Admin permission on Directory): Admin → App Management → Install App → Install Custom App → 36-char App Version ID (https://support.procore.com/products/online/user-guide/company-level/admin/tutorials/install-a-custom-app, https://developers.procore.com/documentation/building-apps-install-arch). Until installed, company/project endpoints return 401/403.
- Production credentials: promote a version carrying a Data Connector to Production (https://developers.procore.com/documentation/building-apps-promote-manifest). Production Client Secret is shown **once** — copy it then (https://developers.procore.com/documentation/oauth-keys).
- Promotion is gated by **organization verification** (https://developers.procore.com/documentation/verification-and-production-access): business email required (gmail/yahoo/outlook rejected); role is *Private Developer* (attestation, no app review) or *Marketplace Partner* (Partnership Agreement + certification — required if the app is sold/reused across customers). No review SLA published → timeline unknown.
- Cost of a Procore subscription for a company to install the app: not published — unknown.

### 1.3 OAuth flow
- Authorization Code. GET `/oauth/authorize?client_id&response_type=code&redirect_uri&state` → single-use code (10 min) → POST `/oauth/token` (form: `grant_type=authorization_code`, `code`, `client_id`, `client_secret`, `redirect_uri`). Access token 5400 s; refresh rotates the refresh token (https://developers.procore.com/documentation/oauth-auth-grant-flow, .../oauth-endpoints).
- Scopes: **Procore has no OAuth scope parameter.** Access follows the authorizing user's company/project membership and permissions; no `scope` in our request is correct. Consent = user signs in and clicks Allow; the only admin gate is the company-level app install. High confidence.

### 1.4 Gotchas
- Redirect URI must match **exactly** (incl. trailing slash); https required for web apps; dynamic URIs unsupported; `http://localhost` is registered by default (https://developers.procore.com/documentation/oauth-keys, .../troubleshooting).
- Sandbox and production credentials/tokens are **not interchangeable**. The code hardcodes `login.procore.com` / `api.procore.com`, so **sandbox credentials will fail against the code's production endpoints** — production credentials (verification + promotion) are required for the connect flow.
- App must be installed in the company (Company Admin) and the authorizing user must be a project member.
- Our code calls `/rest/v1.0/projects?company_id=`; the current Quick Start shows `/rest/v1.1/projects?company_id=` plus a `Procore-Company-Id` header. The v1.0 variant is untested here.
- Procore's refresh example includes `redirect_uri`; our `refresh_access_token()` omits it — verify refresh works.
- Multi-company distribution needs Marketplace Partner verification + certification.

### 1.5 Time estimate
- Fly → `PROCORE_CLIENT_ID` in `.env` (sandbox creds): **~15–30 min** (Procore markets "zero to authenticated in 15 minutes"; sandbox ready ~5 min). Estimate, Medium confidence.
- Working production connect adds: org verification (email-gated, unknown) + promotion + Company Admin install in a real Procore company. Same day to days — unknown.

## 2. Autodesk Construction Cloud / BIM 360 via APS

### 2.1 Register the app
Portal: https://aps.autodesk.com → profile menu → My applications (https://aps.autodesk.com/en/docs/oauth/v2/tutorials/create-app/, https://get-started.aps.autodesk.com/).
1. Sign in / create an Autodesk account.
2. Create a **developer hub**: manage.autodesk.com → Products and Services → Hubs → Create hub → "APS developer hub" → Create & Activate. A hub needs an APS plan; the **Free tier** suffices. Pricing page: "A payment method is required to verify your identity. You won't be charged unless you choose to upgrade" (https://aps.autodesk.com/pricing).
3. Hub → Applications → **Create application** → type **Traditional Web App** (server-side, keeps a secret).
4. **Callback URL** = `https://leanaiconstruction.com/api/v1/integrations/autodesk/callback`. Multiple callbacks allowed, up to 50 (https://aps.autodesk.com/blog/multiple-callbacks-now-supported-aps).
5. **API Access**: tick **Data Management API** and **Forma API (formerly ACC) / BIM 360 API**. APIs added after creation are not auto-selected — edit app settings to enable them.
6. Save changes → copy **Client ID** and **Client Secret** (App settings).
Who can register: any Autodesk account that can create/administer a developer hub — no ACC Account Admin role needed for credentials. High confidence.

### 2.2 Sandbox, cost, real access
- Credentials: free (APS Free tier; monthly usage caps on paid APIs; payment method for identity verification).
- APS provides **no ACC/Forma data sandbox**. Hubs/projects require a real Forma (ex-ACC) hub: self-serve **30-day trials** exist (Forma Build Essentials, Forma Data Management, Forma Design Collaboration — https://help.autodesk.com/cloudhelp/ENG/Docs-Trials-Subscriptions/files/Start_Trial.html, https://getconstructioncloud.autodesk.com/build-trial). Beyond 30 days it is paid; price not published — unknown. Medium-High confidence.
- ACC was rebranded **Autodesk Forma** (KB 2026-05-20: https://www.autodesk.com/support/technical/article/caas/sfdcarticles/sfdcarticles/Clarification-on-BIM-360-Glue-BIM-360-End-of-Life-EOL-Autodesk-Docs-Autodesk-Forma-and-Product-Transition.html). API doc paths still resolve; BIM 360 endpoints documented as forward compatible.

### 2.3 OAuth flow
- Authorization code (3-legged): GET `https://developer.api.autodesk.com/authentication/v2/authorize` (`response_type=code`, `client_id`, `redirect_uri`, `scope`, `state`) → code → POST `.../authentication/v2/token` with `grant_type=authorization_code`, `code`, `redirect_uri` and `Authorization: Basic base64(client_id:client_secret)`. Returns `access_token` (`expires_in` 3599) + `refresh_token`. Client auth in header OR body, never both (https://aps.autodesk.com/en/docs/oauth/v2/tutorials/get-3-legged-token/, https://aps.autodesk.com/en/docs/oauth/v2/reference/http/gettoken-POST/).
- Our `token_auth="basic"` matches the vendor — no change needed.
- Scopes: `data:read` covers `/project/v1/hubs` and `/project/v1/hubs/{hub_id}/projects`. `account:read` only for Account Admin/Hub Admin endpoints; `user:read` for profile. Our `data:read data:write account:read user:read` works but requests write + extra consent for read-only listing; trimming to `data:read` (+ `account:read` if Hub Admin calls are added) is enough (https://aps.autodesk.com/en/docs/oauth/v2/developers_guide/scopes/).

### 2.4 Gotchas
- `redirect_uri` must match the registered callback URL exactly (pattern match); mismatch fails auth (https://aps.autodesk.com/en/docs/oauth/v2/reference/http/authorize-GET/, get-started page).
- **Per-hub provisioning**: before the app can read a hub, that hub's **Account Admin** must add it under Account Admin → **Custom Integrations** → Add custom integration (paste Client ID; select Account Administration and/or Document Management; BIM 360 also needs enterprise-plan activation) — https://get-started.aps.autodesk.com/, https://aps.autodesk.com/en/docs/acc/v1/tutorials/getting-started/. Without it, hub/project calls are denied. Each customer hub repeats this.
- Regional data residency: hubs live in a region (US, EMEA, GBR, DEU, CAN, AUS, IND, JPN). Most Forma services route automatically; Hub Admin endpoints need a `region` / `x-ads-region` header and EMEA vs US data is separate. Our code sends no region header — fine for `/project/v1/hubs`, not for Hub Admin (https://aps.autodesk.com/en/docs/acc/v1/overview/acc-regions, .../field-guide/admin/).
- No app review for a traditional web app; public App Store listing is a separate process — not researched.
- Distinct scope names `user-profile:read` vs `user:read`; portal labels may read "Forma API (formerly ACC)" or "BIM 360 API".

### 2.5 Time estimate
- Fly → `AUTODESK_CLIENT_ID` in `.env`: **~10–20 min** (sign in, hub, app, callback URL, API access, copy creds) if an Autodesk account exists. Estimate, Medium confidence.
- To first listed projects: + time to stand up a 30-day Forma trial hub (self-serve, same day) or have a customer's Account Admin add the Client ID (requires them, unknown delay).

## 3. Minimum action list for Fly
1. Set `INTEGRATIONS_PUBLIC_BASE_URL=https://leanaiconstruction.com/api/v1` in production env.
2. Procore: free Developer Portal account → app → version with Data Connector/User Level Auth → copy sandbox Client ID/Secret → set `PROCORE_CLIENT_ID` / `PROCORE_CLIENT_SECRET`; register the Redirect URI on the Credentials tab.
3. Procore production (needed by the code): verify org, promote version, generate production secret (shown once), swap env vars, install app in the target company as Company Admin.
4. Autodesk: APS account → developer hub (Free) → Traditional Web App → callback URL → enable Data Management + Forma/BIM 360 APIs → copy creds → set `AUTODESK_CLIENT_ID` / `AUTODESK_CLIENT_SECRET`.
5. Autodesk data: create a Forma trial hub, or have a customer Account Admin add the Client ID under Custom Integrations.
6. Then `GET /api/v1/integrations/catalog` should show both as `available`.

## 4. Unknowns (not published, not guessed)
- Procore: verification/review turnaround; Procore subscription cost for the installing company.
- Autodesk: Forma/ACC subscription pricing beyond trial.
- Untested here: Procore `/rest/v1.0/projects` (our code) and refresh without `redirect_uri`.
