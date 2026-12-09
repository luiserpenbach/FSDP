# Fluid Systems Development Platform

FSDP is a greenfield web platform for connected fluid-system design data. The MVP implements a thin digital thread: projects, fluid systems, controlled P&ID drawings (the Drafting editor), component catalog selection, requirements traceability, BoM snapshots, and change impact.

## Documentation

- [Product requirements](docs/requirements.md): original user requirements, product goals, epics, MVP scope, deferred scope, and current implementation coverage.
- [Architecture](docs/architecture.md): high-level system architecture and digital-thread model.
- [Implementation guide](docs/implementation.md): repository structure, backend API, data model, frontend workflow, and verification commands.
- [Gap analysis](docs/gap-analysis.md): verified bugs, P&ID/BoM usability gaps, authentication and deployment readiness (Vercel demo, internal server + Tailscale), and prioritized roadmap.
- [Codebase review (2026-10)](docs/codebase-review.md): verified bugs, simplification plan, canonical workflow and feature scope, and the "better than Excel" bar with a phased plan.
- [Part catalog concept](docs/part-catalog-concept.md): proposed fully featured Parts Catalog (object model, P&ID/BoM thread, UX, phases). Not yet implemented.
- [P&ID professional upgrade plan](docs/pid-professional-upgrade-plan.md): plan to grow the original Diagrams editor (since retired in favour of Drafting) into an AutoCAD/KiCad-grade P&ID tool (schematic engine, sheets and title blocks, ISA symbol library, first-class lines, tag schemes, vector/DXF export, generated lists, DRC, revision control). Phases 0–3 (engine, drawings and sheets, title blocks, PDF/PNG export, symbol library, tag schemes, first-class lines and connectors) are delivered; later phases are not.

## Stack

- Backend: FastAPI, SQLAlchemy, Alembic, PostgreSQL
- Frontend: React, TypeScript, Vite; the Drafting editor runs on an in-house SVG schematic engine (`frontend/src/engine`)
- Local infrastructure: Docker Compose PostgreSQL

## Authentication

All API routes (except `/health` and `/auth/login`) require a signed-in user. Sessions are
JWTs stored in an httpOnly cookie; the frontend shows a login page until a session exists.

- Configure the backend via environment variables with the `FSDP_` prefix
  (see `backend/.env.example`). Set a strong `FSDP_SECRET_KEY`: the API refuses to
  start with the built-in default unless `FSDP_ALLOW_INSECURE_SECRET=true` (local
  development only). Set `FSDP_SESSION_COOKIE_SECURE=true` when serving over HTTPS.
- The first admin account is created automatically at startup from
  `FSDP_ADMIN_EMAIL` / `FSDP_ADMIN_PASSWORD` (idempotent; skipped if unset).
- Admins manage further accounts via `POST /auth/users`, `GET /auth/users`, and
  `PUT /auth/users/{id}` (roles: `admin`, `engineer`, `viewer`).
- Every create/update/delete is recorded in the change log with the acting user;
  recent changes are visible on the Reviews page and via `GET /changes`.
- Projects are open to every user by default. An owner or an administrator can make a
  project **members only** (Settings → Project Access): it then disappears for everyone
  else, including from search, part where-used, change impact, and the change history.
  Members are viewers, engineers, or owners of that project; the creator of a project is
  its first owner.
- Single sign-on with any OpenID Connect provider (Okta, Entra ID, Google Workspace,
  Keycloak): set `FSDP_OIDC_ISSUER`, `FSDP_OIDC_CLIENT_ID`, `FSDP_OIDC_CLIENT_SECRET`, and
  `FSDP_OIDC_REDIRECT_URL` (the public URL of `/auth/sso/callback`). A first sign-in
  creates a viewer account (`FSDP_OIDC_DEFAULT_ROLE`); set
  `FSDP_PASSWORD_LOGIN_ENABLED=false` to leave passwords to administrators only.
- Repeated failed sign-ins lock the account for a few minutes
  (`FSDP_LOGIN_MAX_FAILURES`, `FSDP_LOGIN_LOCK_MINUTES`).
- Scripts and integrations authenticate with personal API tokens created under
  Settings → API Tokens and sent as `Authorization: Bearer fsdp_pat_...`. A token acts
  with its owner's role:

  ```bash
  curl -H "Authorization: Bearer $FSDP_TOKEN" "https://fsdp.example.com/api/search?q=HV-1042"
  ```

## Current MVP Capabilities

- Sign in/out with per-user accounts (admin/engineer/viewer; viewers are read-only) and
  an actor-stamped change history; admins manage accounts from the Settings page.
- Create, select, update, and delete projects and fluid systems.
- Find anything from anywhere with Ctrl+K: tags, line numbers, drawings, parts,
  requirements, and systems across all projects, opening the drawing and sheet with the
  item centred.
- Reuse drawings: duplicate any drawing, released ones included, with all its sheets
  into a new draft in the same or another project. A copy remembers its source; the
  drawing panel links both ways and compares a copy with its source (tags, parts, line
  data), matching items by id so a renamed tag reads as a change.
- Draft P&IDs in paper space on the Drafting page, the single P&ID editor: controlled drawings with numbers,
  titles, sheets, and revisions; frames with zones, a bound title block, revision
  table, general notes, proprietary notice, and generated symbol and instrument
  letter legends; a 104-symbol ISA/ISO library with composable actuators and
  instrument bubble styles; per-project tag schemes with suggestion, validation,
  and renumbering; lines with classes, conditions, inline spec labels and
  markers, crossing hops, and a line legend; equipment nozzles; off-page
  connectors that resolve to sheet and zone; align, distribute, copy/paste,
  find, and measure; wires that connect by geometry with derived junctions;
  undo/redo; connectivity and tag checks; and PDF, PNG, and SVG export at paper
  size. Writers draw or import (SVG, including Inkscape files) custom symbols with
  connection ports from the library panel.
- Keep a safety register per project on the Safety page: hazards with category,
  severity, likelihood, derived risk, mitigation, status, and owner in a sortable,
  inline-editable table with a risk matrix, linked to tagged drawing items (opening
  them in Drafting) and to requirements.
- Run engineering calculations on the Analysis page with results computed and stored
  on the server next to their inputs: pressure drop of a liquid through line segments
  in series (Darcy-Weisbach, fittings, valve Cv, elevation; segments can be filled
  from a drawing's line list) and relief valve orifice sizing for gas and liquid
  service following API 520 Part I, with the next API 526 orifice letter, warnings,
  and stated assumptions. These are preliminary sizing aids, not a substitute for a
  checked design calculation.
- The drawing design rule check also warns about trapped volumes: line sections that
  can be closed in by valves on every side with no relief device or vent.
- Diagrams from the retired Diagrams editor are import-only: Drafting lists every
  legacy diagram of the project, grouped by system, and converts them into drawings
  (a hint shows while some are unconverted); converted diagrams can be deleted.
- Create, select, update, and delete catalog parts with qualification/certification
  status tracking, and assign them to symbols and equipment on drawings.
- Create, select, update, and delete requirements; trace them to tagged drawing items
  or whole drawings. Links made to legacy components show read-only.
- Generate drawing BoM snapshots with history, release workflow, revision diffs,
  procurement-readiness checks, project-wide roll-up, and CSV/XLSX export. Legacy
  diagram BoMs remain as read-only history.
- Inspect the change impact of a part or requirement on drawings, tags, requirements,
  parts, and BoMs on the Reviews page, with links that open the drawing, sheet, and
  tag in Drafting.

## Demo drawing

`python -m app.seed` adds drawing **TS-0100**, a full A1 P&ID of a LOX / liquid methane
test stand (two run tanks, helium pressurization with a control loop, nitrogen purge,
relief and vent lines, feed lines to an engine, an emergency-shutdown interlock): about
200 items drawn only with the built-in symbol library, with catalog parts assigned and
no design rule errors. It is also added to databases seeded before it existed.

![Demo P&ID TS-0100](docs/images/demo-test-stand-pid.png)

The seed also adds a scale demo as its own project, **Super Heavy Booster
(illustrative)**: drawing **SHB-0100**, seven A0 sheets and about 4,600 items covering
the tanks, propellant distribution, autogenous pressurization, stored gas, and all 33
engines drawn out, linked by 186 off-page connector pairs. It is an illustration from
public descriptions with invented tags, sizes, and pressures, not design data
(`frontend/src/engine/demo/boosterPid.ts`, stored as `backend/app/demo/booster_pid.json`).

The drawing is generated by the drafting engine
(`frontend/src/engine/demo/testStandPid.ts`) and stored as
`backend/app/demo/test_stand_pid.json`; after changing the builder or a symbol, refresh
the file with `UPDATE_DEMO_PID=1 npm test` in `frontend/`.

## Running the Full Stack (Docker)

```bash
docker compose up -d --build
docker compose exec api python -m app.seed   # optional demo data
```

Serves the app at `http://localhost:8080` (frontend + same-origin `/api` proxy) with
migrations applied automatically. Configure secrets and the admin login via a `.env`
file next to `docker-compose.yml` (Compose refuses to start without `FSDP_SECRET_KEY`) — see [infra/README.md](infra/README.md), which also
documents the internal Tailscale deployment, a public server behind Cloudflare Tunnel
(with Cloudflare Access and R2 backups), and the Vercel demo setup.

## Local Development

1. Start the database (Compose needs `FSDP_SECRET_KEY` set, e.g. in `.env`, even
   for the database alone):

   ```powershell
   docker compose up -d db
   ```

2. Run backend commands from `backend/`:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -e ".[dev]"
   alembic upgrade head
   $env:FSDP_ALLOW_INSECURE_SECRET = "true"   # or set a real FSDP_SECRET_KEY
   $env:FSDP_ADMIN_EMAIL = "you@example.com"
   $env:FSDP_ADMIN_PASSWORD = "a-strong-local-password"
   uvicorn app.main:app --reload
   ```

   The admin variables seed your first login; afterwards create additional users
   from the API (`POST /auth/users`).

3. Run frontend commands from `frontend/`:

   ```powershell
   npm install
   npm run dev
   ```

The backend serves OpenAPI docs at `http://localhost:8000/docs`. The frontend expects the API at `http://localhost:8000` unless `VITE_API_BASE_URL` is set.

## Verification

Run backend checks from `backend/`:

```powershell
python -m pytest
python -m ruff check .
```

Run frontend checks from `frontend/`:

```powershell
npm test
npm run build
```

To let the API index and check sheets without a browser (optional; the Docker image
does this itself), bundle the engine and point the API at it:

```powershell
cd frontend; npm run build:engine
$env:FSDP_ENGINE_CLI = "<repo>/frontend/dist-engine/engine-cli.mjs"   # needs Node on PATH
```

See "Server-side index and DRC" in the [implementation guide](docs/implementation.md).
