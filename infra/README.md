# FSDP Deployment

Three supported deployment shapes share one backend container image:

1. **Internal server behind Tailscale** — full stack via `docker-compose.yml`, reachable only on the tailnet.
2. **Public server behind Cloudflare Tunnel** — the same Compose stack on a small VPS,
   reachable at a hostname on your Cloudflare domain, with no inbound port open and
   (recommended) Cloudflare Access in front. The default choice for a hosted instance.
3. **Vercel demo** — frontend on Vercel, backend container on a small host, managed Postgres.

Shapes 1 and 2 keep everything on one host: Postgres, uploaded part documents, and the
API's background sheet re-indexing all live there, nothing sleeps, and a small VPS costs
a few euros a month. Shape 3 spreads the app over three services; their free tiers sleep
and lose uploads on redeploy, and Vercel's Hobby plan is for non-commercial use only.

Authentication is built in; both shapes require setting a strong `FSDP_SECRET_KEY` and the
bootstrap admin credentials. Compose and the API both refuse to start without a non-default
`FSDP_SECRET_KEY`. See `backend/.env.example` for every backend variable.

---

## 1. Full stack with Docker Compose (local or internal server)

```bash
# From the repository root. Compose reads variables from a .env file next to it.
cat > .env <<'EOF'
FSDP_DB_PASSWORD=<strong-db-password>
FSDP_SECRET_KEY=<output of: python -c "import secrets; print(secrets.token_urlsafe(48))">
FSDP_ADMIN_EMAIL=you@amphora.example
FSDP_ADMIN_PASSWORD=<strong-admin-password>
FSDP_SESSION_COOKIE_SECURE=true   # true whenever served over HTTPS (Tailscale serve is HTTPS)
EOF

docker compose up -d --build
docker compose exec api python -m app.seed   # optional demo data
```

- App: `http://localhost:8080` (nginx serving the frontend, proxying `/api` → backend).
- API direct (debugging): `http://127.0.0.1:8000` — bound to loopback only.
- Postgres: `127.0.0.1:5432` — loopback only.
- Migrations run automatically when the api container starts.
- The api image is built from the repository root (`context: .`, `dockerfile:
  backend/Dockerfile`): it bundles the schematic engine from `frontend/` and ships Node
  to run it, so the server indexes and checks sheets itself (see "Server-side sheet
  index" below).
- Local frontend dev (`npm run dev` on :5173) still works against the compose db+api.

## 2. Internal server on Tailscale

On a Linux box (VM or bare metal) that will host FSDP for the team:

```bash
# 1. Join the tailnet
curl -fsSL https://tailscale.com/install.sh | sh
sudo tailscale up

# 2. Clone the repo, create .env as above (FSDP_SESSION_COOKIE_SECURE=true), then:
docker compose up -d --build

# 3. Expose over HTTPS to the tailnet only (never use `tailscale funnel` for this).
sudo tailscale serve --bg --https=443 http://localhost:8080
```

The app is now at `https://<machine-name>.<tailnet>.ts.net` for tailnet members only,
with a valid TLS certificate managed by Tailscale. App-level login still applies on top
of network access — keep both layers.

### Backups

Engineering data lives in the Postgres volume, and uploaded part documents (datasheets,
certificates) in the `catalog-files` volume, mounted at `/app/var` in the API container.
Back up both. Install a nightly dump:

```bash
sudo tee /etc/cron.daily/fsdp-backup > /dev/null <<'EOF'
#!/bin/sh
set -e
BACKUP_DIR=/var/backups/fsdp
mkdir -p "$BACKUP_DIR"
cd /path/to/FSDP
docker compose exec -T db pg_dump -U fsdp fsdp | gzip > "$BACKUP_DIR/fsdp-$(date +%F).sql.gz"
docker compose exec -T api tar -czf - -C /app/var . > "$BACKUP_DIR/fsdp-files-$(date +%F).tar.gz"
find "$BACKUP_DIR" -name 'fsdp-*.gz' -mtime +30 -delete
EOF
sudo chmod +x /etc/cron.daily/fsdp-backup
```

Copy the backup directory off-box (or to cloud storage) for real durability.

### Updating

```bash
git pull
docker compose up -d --build   # migrations run on api start
```

## 3. Public server behind Cloudflare Tunnel

The full Compose stack runs on one Linux server. A `cloudflared` container (in
`docker-compose.yml`, behind the `tunnel` profile) dials out to Cloudflare and carries
traffic for `https://fsdp.example.com` to the `web` container, so the server has no
open web port and Cloudflare supplies TLS. Replace `fsdp.example.com` with a hostname
on your Cloudflare domain throughout.

```
Browser ─► fsdp.example.com (Cloudflare: TLS, Access login)
              └─ Cloudflare Tunnel ─► cloudflared ─► web (nginx) ─► api ─► db
```

### 3.1 Server

- Any Linux VPS with 2 vCPUs and 4 GB of RAM is enough (for example a Hetzner CX23 or
  the Arm CAX11; the images build on x86-64 and arm64). Pick a region near the users.
- Install Docker: `curl -fsSL https://get.docker.com | sh`.
- Allow only SSH inbound, in the provider's firewall (e.g. Hetzner Cloud Firewall).
  Docker's published ports bypass `ufw`, so a host firewall alone does not close them;
  `FSDP_WEB_BIND=127.0.0.1` below keeps the web port on loopback as well. To close SSH
  too, join the server to Tailscale and SSH over the tailnet.

### 3.2 Tunnel

In the Cloudflare dashboard, open **Zero Trust → Networks → Tunnels** (the menu names
move from time to time; search for "Tunnels"):

1. **Create a tunnel** of type **Cloudflared** and name it, e.g. `fsdp`.
2. On the install step, copy the token: the long `eyJ…` string after `--token` in any of
   the install commands. Do not install the connector on the host; Compose runs it.
3. Add a **public hostname** (newer dashboards: **published application route**):
   subdomain `fsdp`, your domain, service type **HTTP**, URL **`web:80`**. Cloudflare
   creates the DNS record itself.

### 3.3 Configure and start

Create `.env` next to `docker-compose.yml`:

```bash
cat > .env <<'EOF'
FSDP_DB_PASSWORD=<strong-db-password>
FSDP_SECRET_KEY=<output of: python3 -c "import secrets; print(secrets.token_urlsafe(48))">
FSDP_ADMIN_EMAIL=you@example.com
FSDP_ADMIN_PASSWORD=<strong-admin-password>
FSDP_SESSION_COOKIE_SECURE=true
# Web port on loopback only; the tunnel reaches web inside the Compose network.
FSDP_WEB_BIND=127.0.0.1
# Start cloudflared with every `docker compose` command, and its token.
COMPOSE_PROFILES=tunnel
CLOUDFLARE_TUNNEL_TOKEN=<token from 3.2>
EOF
chmod 600 .env

docker compose up -d --build
docker compose exec api python -m app.seed   # optional demo data
```

Check: `docker compose ps` lists `cloudflared` as healthy, the tunnel shows **Healthy**
in the dashboard, and `https://fsdp.example.com` shows the sign-in page. `docker compose
logs cloudflared` explains a tunnel that does not connect (usually a wrong token).

For single sign-on, set `FSDP_OIDC_REDIRECT_URL=https://fsdp.example.com/api/auth/sso/callback`
and register that URL with the identity provider.

### 3.4 Cloudflare Access (recommended)

Access puts a Cloudflare login in front of the hostname, so nobody reaches the app's own
login page without passing it first. It is free for up to 50 users.

1. **Zero Trust → Access → Applications → Add an application → Self-hosted**, domain
   `fsdp.example.com`.
2. Add a policy with action **Allow** that includes your users, e.g. **Emails ending in**
   `@example.com` or a list of addresses.
3. Under login methods, keep **One-time PIN** (a code by email), or add Google, Microsoft
   Entra ID, or another OpenID Connect provider.

What changes for users and scripts:

- People sign in twice: Access, then FSDP. With the same identity provider for both
  (FSDP's OIDC settings), the second sign-in is one click.
- Scripts using personal API tokens (`Authorization: Bearer fsdp_pat_...`) are stopped
  by Access unless they also present an Access service token. Create one under
  **Access → Service credentials → Service Tokens**, add a policy with action
  **Service Auth** that includes it, and send both headers alongside the bearer token:

  ```bash
  curl -H "CF-Access-Client-Id: $CF_ACCESS_CLIENT_ID" \
       -H "CF-Access-Client-Secret: $CF_ACCESS_CLIENT_SECRET" \
       -H "Authorization: Bearer $FSDP_TOKEN" \
       "https://fsdp.example.com/api/search?q=HV-1042"
  ```

- An uptime monitor needs `https://fsdp.example.com/api/health` without a login: add a
  second self-hosted application for exactly that path with a **Bypass** policy that
  includes **Everyone**. The more specific path wins.

### 3.5 Cloudflare settings and limits

- **SSL/TLS → Edge Certificates → Always Use HTTPS**: on. (The SSL/TLS mode does not
  apply to tunnel traffic.)
- Leave **Rocket Loader** off for this hostname and add no "Cache Everything" rule.
  Hashed files under `/assets/` already carry long-lived cache headers, and Cloudflare
  does not cache HTML or API responses by default.
- Cloudflare ends a request after about 100–120 seconds without a response (error 524);
  only Enterprise plans can raise that. Only **Re-index project** on a very large
  project can take that long, and it continues where it stopped when run again.
- Request bodies are capped at 100 MB on the Free and Pro plans; FSDP's nginx already
  caps uploads at 10 MB.

### 3.6 Backups to Cloudflare R2

Install the nightly dump from "Backups" in section 2, then copy each night's files off
the server to R2 (10 GB of storage free):

1. **R2 → Create bucket**, e.g. `fsdp-backups`. Under the bucket's settings, add an
   object lifecycle rule that deletes objects after, say, 90 days.
2. **R2 → Manage API tokens → Create API token** with **Object Read & Write** on that
   bucket only. Note the access key ID, secret access key, and the S3 endpoint
   `https://<account-id>.r2.cloudflarestorage.com`.
3. On the server, `sudo apt-get install -y rclone`, then create
   `/root/.config/rclone/rclone.conf` (mode 600):

   ```ini
   [r2]
   type = s3
   provider = Cloudflare
   access_key_id = <access key id>
   secret_access_key = <secret access key>
   endpoint = https://<account-id>.r2.cloudflarestorage.com
   acl = private
   # The token can write objects but not create buckets.
   no_check_bucket = true
   ```

4. Add one line at the end of `/etc/cron.daily/fsdp-backup` (it runs as root):

   ```sh
   rclone copy "$BACKUP_DIR" r2:fsdp-backups --include 'fsdp-*.gz'
   ```

Run `sudo /etc/cron.daily/fsdp-backup` once and check that the files appear in the bucket.
Rehearse a restore before relying on it, e.g. on a scratch server:
`gunzip -c fsdp-<date>.sql.gz | docker compose exec -T db psql -U fsdp fsdp` into an
empty database, and unpack the files archive into the `catalog-files` volume.

### 3.7 Updating

```bash
git pull
docker compose up -d --build   # migrations run on api start
```

`cloudflared` is pinned in `docker-compose.yml`. Raise the tag now and then (Cloudflare
stops supporting releases older than about a year) and run `docker compose up -d`.

## 4. Vercel demo (frontend on Vercel, backend on a container host)

For a hosted team instance, section 3 is cheaper and simpler. Vercel's Hobby plan is for
non-commercial use, so company use needs a Pro seat per member.

### 4.1 Database — Neon (or Supabase/RDS)

Create a Postgres database and copy its **pooled** connection string. With Neon on
Vercel: **Storage → Create Database → Neon**, then copy `DATABASE_URL` from the
store's `.env.local` tab. Plain `postgres://` / `postgresql://` URLs are accepted;
the API adds the `psycopg` driver itself. Put the database in the same region as the
backend.

### 4.2 Backend — Render (Blueprint), or any container host

**Render:** the repository root has a `render.yaml` Blueprint. In Render choose
**New → Blueprint**, pick this repository, and fill in the prompted values:

| Variable | Value |
| --- | --- |
| `FSDP_DATABASE_URL` | the connection string from 4.1 |
| `FSDP_ADMIN_EMAIL` / `FSDP_ADMIN_PASSWORD` | the first admin login |

The Blueprint generates `FSDP_SECRET_KEY` and sets secure cookies, `FSDP_CORS_ORIGINS=[]`
(same-origin through the Vercel rewrite), hidden OpenAPI docs, and
`FSDP_SEED_DEMO=true` (loads the demo project on first boot; idempotent). Migrations
run on every boot. Note the service URL (e.g. `https://fsdp-api.onrender.com`).

Free-plan caveats: the service sleeps after ~15 idle minutes (the first request then
takes ~1 minute), and its disk is ephemeral, so uploaded part documents do not survive
a redeploy. Use a paid instance with a persistent disk (mount it at
`FSDP_CATALOG_FILES_DIR`) for real use.

**Other hosts** (Fly.io, Railway, …): build `backend/Dockerfile` with the **repository
root** as the build context (`docker build -f backend/Dockerfile .`; the image bundles
the engine from `frontend/`) and set the same variables, plus a strong
`FSDP_SECRET_KEY` and `FSDP_SESSION_COOKIE_SECURE=true`. The container listens on
`$PORT` (default 8000). The Render Blueprint already uses the root context.

### 4.3 Frontend — Vercel

1. Import the GitHub repo in Vercel; set **Root Directory** to `frontend/`.
   Build command `npm run build`, output `dist` (auto-detected for Vite).
2. Edit `frontend/vercel.json`: replace `REPLACE-WITH-YOUR-BACKEND-HOST` with the
   backend host from 4.2. This proxies `/api/*` same-origin, so the session cookie
   and CSV downloads work without CORS.
3. Production builds default the API base to `/api` — no env var needed.
   (Set `VITE_API_BASE_URL` only to point somewhere else explicitly.)

Because the API requires login, the public demo URL exposes nothing without an
account — hand out demo credentials as needed, or create per-person accounts via
`POST /auth/users`.

## Server-side sheet index

Lists, BoMs, search, and release gates read each sheet's stored index and DRC. The
browser computes them on save; the API can also compute them itself by running the same
TypeScript engine under Node, so copied, converted, and revised drawings do not wait for
someone to open them.

| Variable | Default | Meaning |
| --- | --- | --- |
| `FSDP_ENGINE_CLI` | empty (off); `/opt/fsdp/engine-cli.mjs` in the Docker image | Path to the engine bundle. Empty turns the feature off. |
| `FSDP_ENGINE_NODE` | `node` | Node executable (18 or later). |
| `FSDP_ENGINE_TIMEOUT_SECONDS` | `60` | Time limit of one engine run (one drawing). |

- **Docker / Render:** nothing to configure. `backend/Dockerfile` builds the bundle in a
  Node stage, copies it and the Node binary into the API image, and sets
  `FSDP_ENGINE_CLI`. Set `FSDP_ENGINE_CLI=""` on the service to turn it off.
- **Without Docker:** `cd frontend && npm ci && npm run build:engine`, then start the API
  with `FSDP_ENGINE_CLI=<repo>/frontend/dist-engine/engine-cli.mjs` and Node on `PATH`.
  Rebuild the bundle whenever the frontend is updated, so browser and server run the
  same engine.
- **Check:** `GET /api/engine/status` (signed in) returns `{"enabled": true, "available":
  true}`. `POST /api/projects/{id}/reindex` refreshes every stale sheet of a project and
  reports per-sheet errors; writers have it as "Re-index project" on the BoM page.
- Failures never block a request: the sheet stays flagged stale and is refreshed by the
  next run or when it is opened in Drafting. Engine errors are logged by
  `app.services.server_index` with Node's stderr.
- A project-wide re-index runs inside one request (one engine run per drawing); behind a
  proxy with a 60 s read timeout (nginx default) a very large project may need the call
  repeated, which continues where the last one stopped.

## Notes

- `/docs` (OpenAPI) is currently public on the backend; if that matters for the demo
  host, restrict it at the platform level or gate it in a follow-up.
- The api container serves a single uvicorn process; raise `--workers` in
  `backend/docker-entrypoint.sh` if it ever becomes a bottleneck.
- CI (`.github/workflows/ci.yml`) runs ruff + pytest and lint + vitest + build on PRs; the
  backend job builds the engine bundle first so the server-side index tests run the real engine.
