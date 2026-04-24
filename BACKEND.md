# Segment-to-Context FastAPI Backend

This document describes the FastAPI implementation in `backend_fastapi/`, its architecture, runtime behavior, and how it maps to the existing frontend contract.

---

## 1. Overview

This service is a Python/FastAPI implementation of the same backend features provided by `backend/`:

- event ingestion with idempotent `event_id`
- batch ingestion
- realtime SSE event streaming
- user event lookup
- AI-generated user context lookup
- Redis-backed cache and coordination
- Pub/Sub-driven worker processing
- Vertex AI integration with heuristic fallback

The goal is frontend compatibility. The existing frontend can continue calling:

- `POST /api/v1/events`
- `POST /api/v1/events/batch`
- `GET /api/v1/events/stream`
- `GET /api/v1/users/{user_id}/events`
- `GET /api/v1/users/{user_id}/context`

It also supports `/api/...` aliases for the same routes.

---

## 2. Architecture

```text
Frontend
  |
  v
FastAPI app
  |
  +--> Postgres (events, user_contexts)
  +--> Redis (SSE pub/sub, cache, cooldown, locks)
  +--> Pub/Sub (async context jobs)

Separate worker process
  |
  +--> Pub/Sub subscription
  +--> Redis per-user locks
  +--> Postgres recent events
  +--> Vertex AI or heuristic fallback
  +--> Postgres user_contexts upsert
  +--> Redis cache/context_updates publish
```

---

## 3. Important files

| Path | Role |
|------|------|
| `app/main.py` | FastAPI app, middleware, lifespan hooks, route mounting |
| `app/config.py` | Environment configuration |
| `app/database.py` | Async Postgres pool and schema initialization |
| `app/redis_client.py` | Async Redis connection management |
| `app/routes/event_routes.py` | Event ingestion, batch ingestion, SSE stream |
| `app/routes/user_routes.py` | User event list and context lookup |
| `app/services/event_service.py` | Ingestion orchestration and context cache reads |
| `app/services/pubsub_service.py` | Pub/Sub setup and publish helpers |
| `app/services/llm_service.py` | Vertex AI / heuristic context generation |
| `app/workers/context_worker.py` | Pub/Sub message consumer |
| `app/workers/context_processing.py` | Locking, cooldown, context generation pipeline |
| `server.py` | API entrypoint |
| `worker.py` | Worker entrypoint |

---

## 4. Local startup

### API

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python server.py
```

### Worker

Run this in a second terminal:

```bash
source .venv/bin/activate
python worker.py
```

The service defaults to `http://localhost:3000`, matching the frontend default.

---

## 5. Docker

You can start the FastAPI stack with:

```bash
docker compose up --build
```

That starts:

- Postgres
- Redis
- Pub/Sub emulator
- FastAPI API service
- FastAPI worker service

---

## 6. Behavior notes

- Event persistence happens before async job publication, matching the Node backend’s current durability model.
- Context generation is eventually consistent: accepted events are durable immediately, while user context may update shortly after worker processing.
- Redis locks and cooldowns reduce duplicate context regeneration when multiple jobs for the same user arrive close together.
- In local development, missing tenant IDs fall back to `DEFAULT_TENANT_ID`, matching the Node backend behavior.

---

## 7. Testing

The folder includes a pytest suite for route behavior and middleware-level checks. Run:

```bash
pytest
```

Integration-style tests are included but can be skipped with:

```bash
SKIP_INTEGRATION=true pytest
```
