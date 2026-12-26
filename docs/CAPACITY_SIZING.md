# Performance & Capacity Sizing Guide

This guide gives adopters transparent, planning-grade RAM, CPU, disk, and database sizing estimates for running **SupplyShield AI** across four tiers — from a **2 GB developer laptop** up to a **multi-worker PostgreSQL production deployment**.

> **Honesty Note:** Numbers below are **engineering planning estimates**, not synthetic marketing benchmarks. Measure your real workload with `docker stats`, PostgreSQL `pg_total_relation_size()`, and a local load test (see [#198](https://github.com/rajshekharbind/SupplyShield-AI/issues/198)) before committing to hardware.  
> **Cost & License Note:** Every component in all tiers uses free, open-source, Apache-2.0 / BSD-3 / MIT / PostgreSQL-licensed software with **zero mandatory paid API keys**. Only public VPS/domain/storage hosting costs apply if you deploy beyond localhost.

---

## 1. Scaling Progression

```mermaid
flowchart LR
    DEV["Tier 1: Dev Laptop<br/>2 GB RAM · SQLite · Mock LLM"] --> VPS["Tier 2: Single VPS (Core)<br/>4 GB RAM · 2 vCPU · PostGIS"]
    VPS --> AI["Tier 3: AI / Geo VPS<br/>8–16 GB RAM · 4 vCPU · Ollama + Qdrant"]
    AI --> PROD["Tier 4: Multi-Worker Prod<br/>Dedicated PG · Valkey Pub/Sub · N Workers"]
```

---

## 2. Tier-by-Tier Sizing Comparison

| Tier | CPU / RAM / Disk | Stack / Compose Profile | Practical Workload Target* | Key Limitations |
| :--- | :--- | :--- | :--- | :--- |
| **1. Dev Laptop (Local-First)** | 2 cores · **2 GB RAM** · 5 GB free disk | SQLite + FastAPI (`--reload`) + Next.js dev/build + `LLM_PROVIDER=mock` | 1–3 developers, fixture demos, pytest suite (~88 tests) | Single-writer SQLite locking; no PostGIS spatial indexes; no Ollama/Qdrant |
| **2. Single VPS — Core** *(default)* | 2 vCPU · **4 GB RAM** · 40 GB SSD | `docker compose up -d` (`postgres`/`postgis`, `valkey`, `mosquitto`, `mailpit`, `backend`) + `apps/web` + Caddy 2 | ~10–50 active trucks (30–60 s pings), ~5–25 concurrent dashboard operators | Single Uvicorn process; in-memory WebSocket hub; `MemorySaver` LangGraph state resets on restart |
| **3. Single VPS — `--profile ai`** | 4 vCPU · **8–16 GB RAM** · 60–100 GB SSD | Core + `ollama` (`qwen2.5:3b`) + `qdrant` *(add +2–4 GB RAM if also running `--profile geo` OSRM)* | ~25–100 active trucks, low-volume local LLM rescue narratives (1–3 concurrent runs) | CPU-only LLM inference adds several seconds of latency; avoid running heavy embeddings & Postgres on the same tight 8 GB box |
| **4. Multi-Worker Production** | 4–8+ vCPU · **16–32+ GB RAM** · 100+ GB NVMe SSD *(split app & DB nodes)* | Dedicated PostgreSQL 16 + PostGIS, Valkey, N × FastAPI workers, Celery worker(s), Next.js standalone, Caddy/LB | 250–1,000+ active trucks, 100+ concurrent dashboard operators, sustained MQTT bursts | Requires externalizing in-process state (see Section 5 before scaling past 1 backend worker) |

*\*Estimated operational ranges assuming typical dashboard polling/WebSocket updates and periodic rescue agent invocations.*

---

## 3. Estimated Per-Service Footprint (Idle → Moderate Load)

| Service | RAM Estimate | Disk Estimate | Notes |
| :--- | :--- | :--- | :--- |
| `postgres` (PostGIS 16-3.4) | 256 MB – 2+ GB | 200 MB base + telemetry growth | Set `shared_buffers` ≈ 25% of DB RAM on dedicated DB hosts |
| `valkey` (`8-alpine`) | 32 – 256 MB | Minimal (RDB/AOF if enabled) | Cache, broker, optional Pub/Sub |
| `mosquitto` (`2`) | 16 – 64 MB | Minimal | Lightweight MQTT broker |
| `mailpit` *(dev/staging SMTP)* | 24 – 64 MB | Minimal | Replace with real SMTP relay in production |
| `backend` (FastAPI + XGBoost + LangGraph) | 250 – 550 MB / worker | ~1.2 GB container image | `numpy`, `pandas`, `scikit-learn`, `xgboost`, `langgraph` live in-memory per worker |
| `apps/web` (Next.js production) | 150 – 350 MB | ~250–400 MB build artifacts | Lower footprint once standalone build is enabled ([#108](https://github.com/rajshekharbind/SupplyShield-AI/issues/108)) |
| `caddy` (reverse proxy + TLS) | 30 – 80 MB | Minimal (certs + access logs) | Automatic Let's Encrypt TLS & WebSocket upgrades |
| `ollama` (`qwen2.5:3b`, `--profile ai`) | **2.5 – 4.5 GB** *(+ model cache)* | ~2.5 – 5 GB per model | Larger 7B/8B models need 6–10 GB RAM (CPU) or dedicated GPU VRAM |
| `qdrant` (`--profile ai`) | 200 MB – 1+ GB | ~10–50 MB per 10k vectors | Scales with corpus chunk count & embedding dimension |
| `osrm` (`--profile geo`) | 1 – 4+ GB *(region dependent)* | 1 – 10+ GB preprocessed graph | Depends on OpenStreetMap extract size (state vs full country) |

---

## 4. Telemetry Ingestion & Storage Growth Formula

Each telemetry POST (`POST /api/v1/shipments/{id}/telemetry`) writes **one row** to `gps_events` and **one row** to `sensor_readings` (defined in `backend/app/models/telemetry.py`).

### Per-Ping Footprint Assumptions (PostgreSQL)
- `gps_events`: `id`, `shipment_id`, `latitude`, `longitude`, `speed_kmh`, `recorded_at`, `data_source`, plus tuple header & B-tree indexes (`PK` + `ix_gps_events_shipment_recorded`) → **~320 B/row** planning estimate.
- `sensor_readings`: `id`, `shipment_id`, `temperature_c`, `humidity_pct`, `reefer_fault`, `recorded_at`, `data_source`, plus tuple header & B-tree indexes (`PK` + `ix_sensor_readings_shipment_recorded`) → **~280 B/row** planning estimate.
- Combined heap + indexes: **~600 B/ping**. Apply a **1.25× safety factor** for MVCC bloat & WAL/vacuum headroom → **~750 B per combined ping**.

### Formula

```text
pings_per_day = active_trucks * (86400 / interval_seconds) * (avg_active_hours_per_day / 24)
total_rows_per_day = 2 * pings_per_day
daily_storage_bytes ≈ pings_per_day * 750
```

### Example Growth Table

| Fleet Size | Ping Interval | Active Hours/Day | Pings / Day | Total Rows / Day (`gps` + `sensor`) | Raw Storage / Day | Monthly (~30d) | Yearly (~365d) |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **10 trucks** | 60 s | 12 h | 7,200 | 14,400 | ~5.4 MB | ~162 MB | ~2.0 GB |
| **50 trucks** | 30 s | 14 h | 84,000 | 168,000 | ~63 MB | ~1.9 GB | ~23 GB |
| **250 trucks** | 15 s | 16 h | 960,000 | 1,920,000 | ~720 MB | ~21.6 GB | ~263 GB |
| **1,000 trucks** | 10 s | 16 h | 5,760,000 | 11,520,000 | ~4.3 GB | ~130 GB | ~1.58 TB |

Notes:
- Nightly `pg_dump | gzip` backups compress repetitive telemetry timestamps/coordinates by roughly **4×–6×** compared to raw heap + index size.
- `spoilage_predictions` rows are much fewer than GPS pings (created on risk-evaluation triggers, though `feature_contributions` JSON adds ~0.5–1.5 KB/row).
- `audit_logs` grows with user/approval/status events, not raw sensor ticks.
- Plan retention archiving for old telemetry rows once yearly storage approaches disk limits (tracked in [#54](https://github.com/rajshekharbind/SupplyShield-AI/issues/54)).

### Measure Real Table Sizes in PostgreSQL

Replace estimates with measured bytes on your running database:

```sql
SELECT
  relname AS table_name,
  n_live_tup AS approx_rows,
  pg_size_pretty(pg_relation_size(relid)) AS heap_size,
  pg_size_pretty(pg_indexes_size(relid)) AS index_size,
  pg_size_pretty(pg_total_relation_size(relid)) AS total_size
FROM pg_stat_user_tables
WHERE relname IN ('gps_events', 'sensor_readings', 'spoilage_predictions', 'audit_logs')
ORDER BY pg_total_relation_size(relid) DESC;
```

---

## 5. Worker Scaling & PostgreSQL Connection Math

### Uvicorn Worker Guidance
- **Core single VPS (2 vCPU, 4 GB RAM):** Start with **1–2 workers** (with ~300–500 MB RAM each, leaving comfortable headroom for Postgres, Next.js, and OS cache).
- **App host (4–8 vCPU):** Use `workers = min(2 * vCPU, available_worker_ram_gb / 0.6)`. Remember ML inference (`xgboost`) and LangGraph runs are CPU/memory heavier than plain CRUD endpoints.
- **Avoid starving the event loop:** Telemetry ingest already executes in FastAPI's sync threadpool (`#131` / `#132`). Keep blocking SMTP/LLM calls outside long DB transactions (`#138`, `#164`).

### Database Connection Budget

Keep total possible connections comfortably below PostgreSQL `max_connections` (default `100`):

```text
max_app_connections = uvicorn_workers * (pool_size + max_overflow)
                    + celery_workers * (celery_pool_size)
                    + admin_and_migrations_buffer (10)
```

Example for **4 Uvicorn workers** + **2 Celery workers** against `max_connections = 100`:
- `pool_size = 5`, `max_overflow = 5` per Uvicorn worker → `4 × 10 = 40`
- Celery workers (`2 × 5 = 10`)
- Buffer (`10`)
- Total worst-case: **60 / 100** (safe headroom; add **PgBouncer** in transaction-pooling mode once scaling beyond ~8–10 app workers).

### Current Multi-Worker Prerequisites in SupplyShield AI

Before running **> 1 backend worker** in production, review these tracked architecture items:
1. **WebSocket fan-out:** Default `TelemetryBroadcastHub` is in-memory per process — enable Valkey Pub/Sub ([#144](https://github.com/rajshekharbind/SupplyShield-AI/issues/144)).
2. **LangGraph persistence:** Default `MemorySaver` lives in process memory — switch to PostgreSQL checkpointer ([#5](https://github.com/rajshekharbind/SupplyShield-AI/issues/5)).
3. **Configurable DB pool & SQLite WAL:** Tune pool limits explicitly ([#145](https://github.com/rajshekharbind/SupplyShield-AI/issues/145)).
4. **Rate limiting & token revocation:** Back limits/revocations by Valkey rather than local memory ([#12](https://github.com/rajshekharbind/SupplyShield-AI/issues/12), [#28](https://github.com/rajshekharbind/SupplyShield-AI/issues/28)).
5. **Telemetry retention & partitioning:** Archive old GPS/sensor rows or partition monthly when exceeding tens of millions of rows ([#54](https://github.com/rajshekharbind/SupplyShield-AI/issues/54)).
6. **Load verification:** Benchmark p95 latency and pool saturation locally before rollout ([#198](https://github.com/rajshekharbind/SupplyShield-AI/issues/198)).

---

## 6. Related Guides

- [Single-VPS Self-Hosting & TLS Guide (Caddy)](SELF_HOSTING_CADDY.md)
- [Architecture Overview](ARCHITECTURE.md)
- [ML Model Card](ML_MODEL_CARD.md)
- [Licenses & External API Limits](LICENSES.md)
