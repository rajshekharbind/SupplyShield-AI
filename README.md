<div align="center">

# SupplyShield AI

**An open-source, local-first Agentic AI platform for perishable food supply-chain monitoring, spoilage-risk assessment, warehouse & buyer matching, route optimization, and human-approved food rescue coordination.**

[![Release](https://img.shields.io/badge/Release-v0.1.0-0f766e.svg)](CHANGELOG.md)
[![License](https://img.shields.io/badge/License-Apache--2.0-0f766e.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776ab.svg)](backend/README.md)
[![Next.js](https://img.shields.io/badge/Next.js-15-000000.svg)](apps/web/README.md)
[![Tests](https://img.shields.io/badge/pytest-82%20passed-10b981.svg)](tests/README.md)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-10b981.svg)](CONTRIBUTING.md)
[![Conventional Commits](https://img.shields.io/badge/Conventional%20Commits-1.0.0-fe5196.svg)](docs/COMMIT_CONVENTIONS.md)

[Architecture](docs/ARCHITECTURE.md) · [API Reference](docs/API_REFERENCE.md) · [Self-Hosting (Caddy)](docs/SELF_HOSTING_CADDY.md) · [Model Card](docs/ML_MODEL_CARD.md) · [Tech Stack & Licenses](docs/LICENSES.md) · [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md)

</div>

![SupplyShield AI 5-stage concept overview](docs/assets/concept-overview.jpg)

> **Release:** `v0.1.0` — Full vertical slice implemented and verified (**82 passing tests**, clean Next.js 15 production build, zero mandatory cloud/API costs).  
> **Safety Disclaimer:** ML spoilage-risk scores indicate *relative quality-degradation risk* only and **do not** establish microbiological food safety or replace certified food-safety inspections.  
> **Demo Data Notice:** Seeded warehouses, buyers, prices, and simulator telemetry are **synthetic demo data** visibly labeled in the UI.

---

## Why SupplyShield AI?

Normal tracking software tells you:
> *"Your shipment is delayed."*

SupplyShield AI coordinates specialized AI agents and deterministic optimization tools to tell you:
> *"Shipment SHP-1042 (5,000 kg tomatoes) has a 9.5h delay and a cargo temperature spike to 18.5°C. Relative quality risk is elevated. Here are three grounded rescue options with distances, verified capacity/demand status, and estimated costs. Please approve, modify, or reject one."*

### Core Engineering Principles
- **Zero mandatory cost & local-first:** Runs locally with SQLite/Python or Docker Compose (`Core` profile requires no paid APIs or cloud services).
- **Deterministic math, orchestrating LLM:** `scikit-learn`/`XGBoost`, Haversine/`PostGIS`, `OSRM`, and SQL split-matching compute grounded facts; the anti-hallucination grounding validator blocks fabricated IDs or food-safety claims.
- **Human-in-the-loop approval:** No notification or rescue execution runs without authorized `ops_admin` approval via a checkpointed LangGraph `interrupt_before=["human_approval"]` gate.
- **Data provenance & tenant isolation:** Every record carries `organization_id` and `data_source` (`real_partner`, `real_api`, `iot_device`, `synthetic_demo`).

---

## Visual Concept Previews

### Rescue Command Center *(Conceptual Mockup · Synthetic Data)*
![SupplyShield AI Command Center mockup](docs/assets/command-center-mockup.jpg)

### Warehouse, Buyer & Route Rescue Planner *(Illustrative Mockup · Synthetic Data)*
![SupplyShield AI Rescue Planner mockup](docs/assets/rescue-planner-mockup.jpg)

---

## Quick Start

### 1. Backend, Database, ML & Tests (Zero Docker Required)
```bash
git clone https://github.com/rajshekharbind/SupplyShield-AI.git
cd SupplyShield-AI
cp .env.example .env

pip install "./backend[dev,ml,agents]"
alembic -c backend/alembic.ini upgrade head
PYTHONPATH=backend python -m app.db.seed
python -m ml.train            # Optional: train xgb-synthetic-v0.1 (heuristic fallback built in)
python -m pytest -v           # Runs all 82 unit, integration, ML, RAG, MCP & E2E tests
uvicorn app.main:app --app-dir backend --reload --port 8000
```
Open `http://127.0.0.1:8000/docs` for interactive OpenAPI documentation.  
Local demo login seeded by `app.db.seed`: `ops-admin@supplyshield.example.com` (dev-only password constant in `backend/app/db/seed.py`).

`predict_spoilage_risk` returns `fallback_used: false` for trained predictions and
`fallback_used: true` for heuristic results. A missing, unreadable or malformed
artifact triggers a warning with `model_path`, `load_error` and `fallback_used`.
Cached failures do not repeat the warning until the next load attempt.

### 2. Frontend Command Center (Next.js 15 + MapLibre + OpenFreeMap)
```bash
cd apps/web
cp .env.local.example .env.local
npm install
npm run dev                   # http://localhost:3000 (works with Demo Mode or live JWT)
```

### 3. IoT Reefer Fault Simulator
```bash
python -m simulators.cli --mode jsonl --steps 6 --scenario reefer_fault
```

### 4. Docker Compose (Full Local Stack with PostgreSQL 16 + PostGIS + Valkey + Mosquitto + Mailpit)
```bash
docker compose up -d
# Optional profiles:
# docker compose --profile ai up -d    # Adds Ollama + Qdrant
# docker compose --profile geo up -d   # Adds self-hosted OSRM (needs data/osrm/region.osrm)
```

### Verified OS Setup Notes
| OS | Backend / ML / Tests | Frontend (`apps/web`) | Notes |
| :--- | :---: | :---: | :--- |
| **Windows (PowerShell 5.1)** | Verified (Python 3.10.5, 82 tests) | Verified (Node 26, Next.js 15 build) | Use `$env:PYTHONPATH="backend"; python -m app.db.seed` instead of bash `PYTHONPATH=backend ...`; run `.\scripts\dev.ps1` helper tasks. |
| **Linux (Ubuntu CI)** | Verified (Python 3.10, Ruff + pytest) | Verified (Node 22, typecheck + build) | Runs automatically on every push/PR in `.github/workflows/ci.yml`. |
| **macOS** | Community check welcome | Community check welcome | Use standard bash quickstart above; open an issue if you hit platform-specific steps. |

---

## Repository Structure

```text
SupplyShield-AI/
├── apps/web/              # Next.js 15 + TypeScript + MapLibre frontend (6 routes)
├── backend/               # FastAPI, 22 SQLAlchemy models, Alembic PostGIS, Auth/RBAC, REST/WS
├── agents/                # LangGraph 6-agent orchestrator, grounding check, 6 MCP tools, Langfuse hook
├── ml/                    # Seeded synthetic dataset, Ridge vs XGBoost training, heuristic fallback
├── rag/                   # Reference post-harvest guides, heading chunker, offline TF-IDF retriever
├── simulators/            # Bihar -> Patna GPS & reefer fault simulator (JSONL / HTTP / MQTT)
├── integrations/          # Haversine geo, Open-Meteo, OSRM, Mailpit SMTP & Telegram dispatcher
├── tests/                 # 82 passing tests across unit, API, security, ML, RAG, MCP & E2E
└── docs/                  # Architecture, API Reference, Model Card, Licenses, Commit Guide, Issues
```

---

## MVP Agents & MCP Tools

| # | Core Agent | Backing Engine |
| :---: | :--- | :--- |
| 0 | **Master Supervisor** | LangGraph `StateGraph` + `interrupt_before` HITL checkpoint |
| 1 | **Shipment & IoT Monitoring** | FastAPI, telemetry FSM, anomaly detector, Mosquitto MQTT |
| 2 | **Spoilage Risk Prediction** | `xgb-synthetic-v0.1` / `heuristic-v0.1` (`is_safety_guarantee=false`) |
| 3 | **Warehouse Discovery** | Org-scoped radius/temp-zone/capacity search (PostGIS / Haversine) |
| 4 | **Buyer Discovery & Matching** | Priority split-order matcher with honest `unmatched_kg` |
| 5 | **Route Optimization** | Self-hosted OSRM / offline arterial bypass comparison |
| 6 | **Rescue Planning & Verification** | Ranked options, grounding check, Mailpit/Telegram, inspection close |

All 6 reusable custom MCP tools are listed at `GET /api/v1/mcp/tools` and wrapped in `agents/mcp_server.py`.

---

## Roadmap

- [x] **v0.1.0 Core Platform** — Architecture, governance, Docker Compose, 22-table DB + PostGIS migration, Auth/RBAC, Shipments/WebSockets, MQTT Simulator
- [x] **v0.1.0 Monitoring & ML** — Spoilage baseline (`xgb-synthetic-v0.1` + Model Card), cold-chain alerts, matching & external adapters
- [x] **v0.1.0 Agentic Rescue & UI** — LangGraph 6 agents, grounding validator, HITL approval/verify/audit, Next.js 15 Command Center, local RAG, 6 MCP tools
- [ ] **v0.2.0 Community & Production Hardening** — Postgres LangGraph checkpointer, live `Qdrant` embeddings, OR-Tools multi-stop VRP, Playwright E2E, real partner datasets
- [ ] **v1.0.0 Full Rescue Network** — Agents 7–18 expansion plugins, verified cold-chain hardware ingestion, calibrated field ML models

---

## Contributing

We welcome developers, students, researchers, and designers!  
**Important policy:** Please request **issue assignment** before starting implementation.

1. Read [CONTRIBUTING.md](CONTRIBUTING.md), [COMMIT_CONVENTIONS.md](docs/COMMIT_CONVENTIONS.md), and [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).
2. Browse starter tasks in [docs/STARTER_ISSUES.md](docs/STARTER_ISSUES.md) and launch checklist in [docs/RELEASE_CHECKLIST.md](docs/RELEASE_CHECKLIST.md).
3. Comment on an issue to request assignment, wait for maintainer confirmation, then submit a focused PR with tests.

---

## License & Security

- Licensed under the [Apache License 2.0](LICENSE). See [NOTICE](NOTICE) and [docs/LICENSES.md](docs/LICENSES.md).
- To report security vulnerabilities privately, follow [SECURITY.md](SECURITY.md).
