# SupplyShield AI — REST & WebSocket API Reference (`v0.1.0`)

Base URL (local): `http://127.0.0.1:8000`  
Interactive OpenAPI Docs: `http://127.0.0.1:8000/docs`

> All protected endpoints expect `Authorization: Bearer <access_token>`.  
> Every tenant-scoped endpoint enforces strict `organization_id` isolation (`403 Forbidden` on cross-org access).

## Health & Metadata (Public)
| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `GET` | `/` | Root service metadata |
| `GET` | `/api/v1/health/live` | Liveness probe |
| `GET` | `/api/v1/health/ready` | Database readiness probe (`200` / `503`) |
| `GET` | `/api/v1/health/info` | Runtime mode, currency, provider, safety disclaimer |

## Authentication & Tenancy
| Method | Endpoint | Auth / Role | Purpose |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/auth/register` | Public | Create new isolated org + initial `ops_admin` |
| `POST` | `/api/v1/auth/login` | Public | Authenticate (Argon2id) & issue JWT pair |
| `POST` | `/api/v1/auth/refresh` | Refresh JWT | Rotate token pair |
| `GET` | `/api/v1/auth/me` | Any auth | Current user + organization |
| `POST` | `/api/v1/auth/change-password` | Any auth | Update password + audit log |
| `GET` | `/api/v1/organizations/current` | Any auth | Caller's organization |
| `GET` | `/api/v1/organizations/{id}` | Same org | Org details (`403` cross-org) |
| `GET` | `/api/v1/users` | `ops_admin` | List org users |
| `POST` | `/api/v1/users` | `ops_admin` | Provision user in caller's org |
| `GET` | `/api/v1/users/{id}` | `ops_admin` or self | User profile (same org) |
| `PATCH` | `/api/v1/users/{id}/role` | `ops_admin` | Update role (blocks sole-admin demotion) |
| `PATCH` | `/api/v1/users/{id}/status` | `ops_admin` | Enable/disable user (blocks self-lockout) |

## Catalog, Shipments & Live Telemetry
| Method | Endpoint | Auth / Role | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/products` | Any auth | List perishable product specs |
| `POST` | `/api/v1/products` | `ops_admin` | Add product spec and record `product.created`. Temperature min must be below max. Humidity min may equal max. Invalid ranges return 422. |
| `GET` | `/api/v1/shipments` | Any auth | List org shipments (optional `?status=`) |
| `POST` | `/api/v1/shipments` | `ops_admin`, `farmer` | Create shipment + items |
| `GET` | `/api/v1/shipments/{id}` | Same org | Detail + latest GPS & sensor reading |
| `PATCH` | `/api/v1/shipments/{id}/status` | `ops_admin`, `farmer`, `transporter` | Transition status via FSM |
| `POST` | `/api/v1/shipments/{id}/telemetry` | `ops_admin`, `transporter` | Ingest GPS/temp/fault, detect anomalies, broadcast WS |
| `GET` | `/api/v1/shipments/{id}/telemetry` | Same org | Recent GPS & sensor history |
| `WS` | `/ws/shipments/live?token=<jwt>` | Access JWT | Org-scoped real-time telemetry stream |

## Spoilage Risk, Matching, Routing & Weather
| Method | Endpoint | Auth / Role | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/risk/model-info` | Any auth | Active ML model version (or fallback), dataset type, and safety disclaimer |
| `POST` | `/api/v1/risk/preview` | Any auth | Stateless what-if relative spoilage score |
| `POST` | `/api/v1/shipments/{id}/risk/score` | Same org | Score & persist shipment prediction (`is_safety_guarantee=false`) |
| `GET` | `/api/v1/shipments/{id}/risk/history` | Same org | Prediction history |
| `GET` | `/api/v1/warehouses` | Any auth | List org warehouses |
| `POST` | `/api/v1/warehouses` | `ops_admin`, `warehouse_manager` | Create warehouse + verified capacity |
| `GET` | `/api/v1/warehouses/nearby` | Any auth | Filter by `lat`, `lng`, `temp_zone`, `min_kg`, `radius_km`, `days` |
| `GET` | `/api/v1/buyers` | Any auth | List org buyers |
| `POST` | `/api/v1/buyers` | `ops_admin`, `buyer` | Create buyer profile |
| `POST` | `/api/v1/buyers/{id}/orders` | `ops_admin`, `buyer` | Record buyer purchase order |
| `POST` | `/api/v1/buyers/match` | Any auth | Deterministic split-buyer allocation + honest `unmatched_kg` |
| `POST` | `/api/v1/routes/compare` | Any auth | Direct vs bypass route comparison (OSRM/fixture) |
| `GET` | `/api/v1/weather` | Any auth | Cached ambient weather (Open-Meteo/fixture) |

## Rescue Agents, HITL Approval, Verification, Audit & MCP/RAG
| Method | Endpoint | Auth / Role | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/rescue-cases` | Any auth | List org rescue cases |
| `POST` | `/api/v1/rescue-cases` | Any auth | Open rescue case |
| `GET` | `/api/v1/rescue-cases/{id}` | Same org | Full case, recommendations, agent runs, approvals, inspections, notifications |
| `POST` | `/api/v1/rescue-cases/{id}/run-agent` | Same org | Execute LangGraph workflow up to HITL pause |
| `POST` | `/api/v1/rescue-cases/{id}/approve` | `ops_admin` | Approve, modify, or reject; resume graph & dispatch alerts |
| `POST` | `/api/v1/rescue-cases/{id}/verify` | `ops_admin`, `warehouse_manager`, `buyer` | Verify outcome; close only if `quality_passed=true` |
| `GET` | `/api/v1/audit-logs` | `ops_admin` | Filterable immutable org audit trail |
| `GET` | `/api/v1/knowledge/search` | Any auth | Cited local food-handling guidance RAG |
| `GET` | `/api/v1/mcp/tools` | Any auth | Custom MCP tool catalog & Langfuse hook status |
