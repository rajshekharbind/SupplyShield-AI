# Single-VPS Self-Hosting & TLS Guide (Caddy)

This guide documents a reproducible, low-cost single-VPS deployment of **SupplyShield AI** behind **Caddy 2** (Apache-2.0) with automatic HTTPS certificates, firewall lockdown, and scheduled PostgreSQL backups.

> **Cost & License Transparency:** All software referenced here (Ubuntu/Debian, Docker, PostgreSQL/PostGIS, Valkey, Mosquitto, Caddy) is free and open-source. The only external costs for public production hosting are your own VPS + domain name.  
> **External API Warning:** Open-Meteo's public free tier is **non-commercial only (CC-BY 4.0)**. Keep `WEATHER_MODE=fixture` or self-host/license Open-Meteo for commercial operations (see [LICENSES.md](LICENSES.md)).

---

## 1. Deployment Architecture

```mermaid
flowchart LR
    USER["Users & Browsers (HTTPS :443)"] --> CADDY["Caddy 2 Reverse Proxy (Auto Let's Encrypt TLS)"]
    CADDY -->|"app.example.com"| WEB["Next.js Frontend (127.0.0.1:3000)"]
    CADDY -->|"api.example.com + /ws/*"| API["FastAPI Backend (127.0.0.1:8000)"]
    API --> PG["PostgreSQL 16 + PostGIS (Internal :5432)"]
    API --> VK["Valkey (Internal :6379)"]
    API --> MQ["Mosquitto MQTT (Internal :1883)"]
    API --> MP["Mailpit Dev SMTP (Internal :1025)"]
```

Only ports **22** (SSH), **80** (ACME HTTP-01 challenge), and **443** (HTTPS) should be open to the internet. **Never expose `5432`, `6379`, anonymous `1883`, or `8025` publicly.**

---

## 2. Minimum VPS Sizing

| Profile | vCPU / RAM / Disk | Notes |
| :--- | :--- | :--- |
| **Core** *(default)* | 2 vCPU · 4 GB RAM · 40 GB SSD | Runs `postgres`, `valkey`, `mosquitto`, `backend`, `apps/web`, and `caddy` |
| **Core + `--profile ai`** | 4 vCPU · 8–16 GB RAM · 60 GB SSD | Adds local `ollama` (`qwen2.5:3b`) + `qdrant` |
| **Core + `--profile geo`** | 4 vCPU · 8 GB RAM · 60 GB SSD | Adds self-hosted `osrm` (requires preprocessed `data/osrm/region.osrm`) |

Point DNS `A`/`AAAA` records for `app.example.com` and `api.example.com` to your VPS IP before starting Caddy.

For per-service RAM estimates, daily telemetry storage growth formulas, and multi-worker PostgreSQL connection math, see [Performance & Capacity Sizing Guide](CAPACITY_SIZING.md).

---

## 3. Firewall & Base Packages

```bash
# 1. Firewall lockdown (only SSH, HTTP, HTTPS)
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow OpenSSH
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw enable

# 2. Clone repository and prepare env files
git clone https://github.com/rajshekharbind/SupplyShield-AI.git
cd SupplyShield-AI
cp .env.example .env
cp apps/web/.env.local.example apps/web/.env.local
```

Install Docker Engine + Compose plugin and Caddy 2 using their official distro repositories:
- Docker: https://docs.docker.com/engine/install/
- Caddy (Apache-2.0): https://caddyserver.com/docs/install

---

## 4. Production `.env` Checklist (Critical!)

Before starting containers, update `.env` with real, non-default values:

```bash
# Generate a strong secret:
openssl rand -hex 32
```

- `APP_ENV=production`
- `DEMO_MODE=false` *(keep `true` only for public synthetic demos)*
- `JWT_SECRET_KEY=<output of openssl rand -hex 32>`
- `POSTGRES_PASSWORD=<strong unique password>`
- `CORS_ORIGINS=https://app.example.com`
- `WEATHER_MODE=fixture` *(unless licensed/self-hosted for commercial use)*
- `OSRM_MODE=fixture` *(or `local` when `--profile geo` is enabled)*
- Disable anonymous MQTT in `infra/mosquitto/mosquitto.conf` before accepting real device traffic.

Update `apps/web/.env.local`:

```env
NEXT_PUBLIC_API_URL=https://api.example.com
NEXT_PUBLIC_WS_URL=wss://api.example.com
NEXT_PUBLIC_MAP_STYLE_URL=https://tiles.openfreemap.org/styles/liberty
NEXT_PUBLIC_DEMO_MODE=false
```

> **Port Binding Hardening:** In `docker-compose.yml`, bind internal ports on your VPS to localhost (`127.0.0.1:5432:5432`, `127.0.0.1:6379:6379`, `127.0.0.1:8000:8000`, `127.0.0.1:1883:1883`, `127.0.0.1:8025:8025`) or create a `docker-compose.override.yml` removing host mappings for `postgres`/`valkey`/`mailpit`.

---

## 5. Start Services & Configure Caddy

```bash
# 1. Start core backend stack and run Alembic migrations
docker compose up -d --build
docker compose exec backend alembic -c backend/alembic.ini upgrade head

# 2. Build and run Next.js frontend (or manage via systemd / pm2)
cd apps/web
npm ci
npm run build
npm run start -- --hostname 127.0.0.1 --port 3000
```

Configure Caddy using the repository template [infra/caddy/Caddyfile.example](../infra/caddy/Caddyfile.example):

```bash
sudo cp infra/caddy/Caddyfile.example /etc/caddy/Caddyfile
sudo nano /etc/caddy/Caddyfile   # Replace app.example.com & api.example.com
sudo caddy validate --config /etc/caddy/Caddyfile
sudo systemctl reload caddy
```

Caddy automatically obtains and renews Let's Encrypt TLS certificates on first request and upgrades `/ws/shipments/live` WebSockets seamlessly.

---

## 6. Automated Backups & Restore Test

Create `/usr/local/bin/backup-supplyshield.sh` (`chmod +x`):

```bash
#!/usr/bin/env bash
set -euo pipefail

BACKUP_DIR="/var/backups/supplyshield"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
REPO_DIR="/opt/SupplyShield-AI"

mkdir -p "$BACKUP_DIR"
docker compose -f "$REPO_DIR/docker-compose.yml" exec -T postgres \
  pg_dump -U "${POSTGRES_USER:-supplyshield}" "${POSTGRES_DB:-supplyshield}" \
  | gzip > "$BACKUP_DIR/pg_${STAMP}.sql.gz"

# Optional uploaded files archive
if [ -d "$REPO_DIR/data/uploads" ]; then
  tar -czf "$BACKUP_DIR/uploads_${STAMP}.tar.gz" -C "$REPO_DIR/data" uploads
fi

# Retain 14 days locally (copy off-host with restic/rclone for disaster recovery)
find "$BACKUP_DIR" -type f -mtime +14 -delete
```

Schedule nightly via `crontab -e`:

```cron
15 2 * * * /usr/local/bin/backup-supplyshield.sh >> /var/log/supplyshield-backup.log 2>&1
```

**Verify restore regularly** (on a staging/temp DB):

```bash
gunzip -c /var/backups/supplyshield/pg_YYYYMMDDTHHMMSSZ.sql.gz \
  | docker compose exec -T postgres psql -U supplyshield -d supplyshield
```

---

## 7. Upgrade & Smoke-Check Procedure

```bash
cd /opt/SupplyShield-AI
/usr/local/bin/backup-supplyshield.sh
git pull origin main
docker compose up -d --build
docker compose exec backend alembic -c backend/alembic.ini upgrade head

# Smoke checks
curl -fsS https://api.example.com/api/v1/health/live
curl -fsS https://api.example.com/api/v1/health/ready
curl -fsSI https://app.example.com | head -n 10
```

If a release causes issues, check out the previous Git tag (e.g., `git checkout v0.1.0`), rebuild, and restore the pre-upgrade backup only if a migration changed schema state incompatibly.
