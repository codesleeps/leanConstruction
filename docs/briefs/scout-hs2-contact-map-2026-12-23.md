# SCOUT BRIEF — HS2 money trail + who to pitch Lean AI Construction to

Date: 2026-12-23
From: Vega (Orchestrator) for Fly
Deliverable path: /root/.hermes/profiles/scout/workspace/outputs/hs2-contact-map-2026-12-23.md
(work directly in your own workspace; use web search/extract for every claim)

## Context you need (you know nothing of prior conversations)

Fly owns **Lean AI Construction** — a lean-construction analytics web app at
https://leanaiconstruction.com (codebase /root/leanconstruction, repo codesleeps/leanConstruction).
What it does (from the live site):
- **Cost Overrun Model**: tracks original budget, current cost range and spend to date, and
  attributes the gap across the eight lean-waste categories.
- **Programme Timeline**: dated milestones/reviews with status, so schedule slippage is visible
  against the original baseline.
- **Waste tracking** per site, rolled up into cost totals per category; instant dashboard of
  budget, programme, tasks and waste; a plain-language AI assistant grounded in the project's own
  stored cost/programme/task data.
The marketing site already quotes HS2's NAO figures ("£87.7–102.7bn current cost estimate",
"37.1% cost attributed to waste").

Fly's ask, in his words: he pulled Perplexity data on the HS2 budget and who pays for it — his
reading is "the government pays TfL well over original budget" — and wants Scout to find **how to
make contact with the correct department so he can pitch the app**, on the basis that it could
"save about £40M on the overall project".

## What I need from you (numbered, in this order)

### 1. Who actually owns and funds HS2 — correct the record
Map the money and accountability chain with primary sources (NAO reports, DfT annual reports,
HS2 Ltd annual report, gov.uk):
- Sponsor department (DfT) vs delivery body (HS2 Ltd) vs the rail/station works and who is the
  client for each phase (Phase 1 London–Birmingham, Phase 2a, Phase 2b, Euston, Old Oak Common).
- TfL's actual role in HS2 (Euston / Old Oak Common interfaces, TfL as funder via DfT grant) and
  whether TfL pays for any HS2 scope at all. State plainly whether "government pays TfL for HS2"
  is right, half-right or wrong, and what the correct statement is.
- Current official cost range and original budget with the **report name, date and URL** for each
  figure (NAO 2023 HS2 report, 2025/2026 updates if any). Say which figures are official vs
  press estimates.
- Where the £ millions are actually bleeding (e.g. stations, Euston, Phase 2 costs) — 3–5 sourced
  bullets that Fly could use in a pitch.

### 2. The departments/roles to pitch (the core deliverable)
A table of **entities that could actually buy or pilot** a lean-construction cost/schedule/waste
analytics tool for HS2 and its supply chain. For each:
- Organisation, the specific team/function (e.g. HS2 Ltd Commercial, Programme/Performance,
  Digital & Innovation, Supply Chain; DfT HS2 Directorate; TfL Capital Delivery; Tier 1 civils
  contractors and their innovation/procurement teams — e.g. Balfour Beatty VINCI, EKFB,
  Skanska Costain STRABAG JV, Mace Dragados JV, Laing O'Rourke stations).
- Why this team (what pain the app addresses for them).
- **Named public contact where one is officially published** — name + exact role title, official
  email or contact-form URL, LinkedIn URL if public. Rules: do not invent names, emails or phone
  numbers. Every row needs a verification signal: source URL + date checked. Anything you cannot
  confirm is marked UNVERIFIED or omitted — an omitted detail is better than a guess. Public
  senior-team pages, gov.uk people pages, Companies House officer pages, press releases and
  official supplier-portal contact pages are all valid sources.
- Priority: rank A (primary pitch target), B (secondary), C (long shot).

### 3. The legitimate routes in (procurement / supplier onboarding)
How a small vendor gets in front of these teams in the UK public project world in 2026:
- HS2 Ltd supplier/procurement portal and process (what it is, URL, whether open to SMEs);
- DfT procurement routes; TfL's supplier portal and how to register;
- Contracts Finder / Find a Tender (Procurement Act 2023), Innovate UK / DfT innovation
  competitions or SBRI if any exist for construction digital;
- Tier 1 contractor subcontractor/innovation registration portals, and industry routes
  (BuildUK, CCF, Constructing Excellence, Digital Construction Week / HS2 supply chain events);
- State which routes are actually open right now and which are closed or not applicable.

### 4. Reality check on the £40M claim (be blunt)
- What evidence a DfT/HS2/TfL commercial team would demand before acting on an outside claim of
  a £40M saving from an unproven app. What the credible framing is instead (e.g. a small paid
  pilot on one package, benchmarked against baseline).
- Any published data that would let Fly size the saving credibly (waste % on UK construction,
  NAO/ONS/Get It Right Initiative figures, with sources).

## Output format (required)

Save the full findings to the deliverable path above. Structure:
1. **VERDICT** (≤5 lines) — is the "government pays TfL" reading right, and the single best door
   to knock on.
2. **NEXT ACTIONS** — 3–5 concrete, ordered steps Fly could take this week.
3. **WHO FUNDS HS2 — corrected map** (with sources).
4. **CONTACTS TABLE** — priority | org/team | why them | named contact + role (or "no named
   contact published; use X form/portal") | verification source URL + date.
5. **ROUTES IN** — procurement/supplier routes with URLs and open/closed status.
6. **£40M CLAIM — reality check** and the credible alternative framing.
7. **GAPS / UNVERIFIED** — what you could not confirm.

Citations: every figure needs URL + date. Label estimates EST and show the basis. Never invent a
statistic, name, email or phone number. If something is unavailable that is a finding, not a gap
to paper over.

When done, log the task:
`bash ~/.hermes/agents/_shared/log-task-local.sh "scout" "HS2 funding map + contact routes for Lean AI Construction pitch" "completed"`

Reply with a ≤200-word summary: verdict, the best 3 contacts (with verification status), the best
open route in, and what remains unverified.
