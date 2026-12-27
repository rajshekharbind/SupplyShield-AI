# `backend` — FastAPI API Gateway

Implemented **Stages 3–9 & 11**: FastAPI, Pydantic v2, SQLAlchemy 2.0 (22 models, SQLite-portable locally + PostgreSQL 16/PostGIS GiST indexes), Alembic migration `0001`, Argon2id password hashing, JWT access/refresh auth, RBAC guards, strict `organization_id` tenant isolation, WebSocket live telemetry hub, and append-only audit logs.

See [docs/API_REFERENCE.md](../docs/API_REFERENCE.md) for every REST & WebSocket endpoint.

## Commands
```bash
pip install "./backend[dev]"
alembic -c backend/alembic.ini upgrade head
PYTHONPATH=backend python -m app.db.seed
uvicorn app.main:app --app-dir backend --reload --port 8000
```
Interactive OpenAPI docs: `http://127.0.0.1:8000/docs`

## Slow-request warnings

Set `SLOW_REQUEST_THRESHOLD_MS` in the environment or `.env` to configure the
HTTP request latency budget (default: 1000 milliseconds; non-negative).
Responses exceeding the budget emit a structured WARNING with the method, URL
path (without query parameters), status code, elapsed milliseconds, and request
ID. Equal-to-threshold requests are not warned; a zero threshold warns on any
positive elapsed time. Normal request-ID and process-time headers are unchanged.
