# Segment-to-Context FastAPI Backend

This is a FastAPI implementation of the same backend contract used by the node variant. It exposes the same event ingestion, SSE, user context, Redis, Postgres, and Pub/Sub-driven worker features so it can be used with the existing frontend without changes.

## Features

- `POST /api/v1/events` event ingestion with idempotent `event_id`
- `POST /api/v1/events/batch` batch ingestion
- `GET /api/v1/events/stream` realtime SSE event stream
- `GET /api/v1/users/{user_id}/events` recent event lookup
- `GET /api/v1/users/{user_id}/context` AI-generated persona/context lookup
- Redis-backed context cache, cooldown tracking, and per-user worker locks
- Pub/Sub-backed async context generation worker
- Vertex AI support with heuristic fallback for local development

## Start locally

1. Create a virtual environment and install dependencies:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

2. Copy environment variables:

```bash
cp .env.example .env
```

3. Start the API:

```bash
python server.py
```

4. Start the worker in a second terminal:

```bash
python worker.py
```

The API listens on `http://localhost:3000`, which matches the frontend default in `frontend/lib/api.ts`.

## Verified local setup

The setup verified in this workspace was:

- Postgres running in Docker on `localhost:5432`
- Redis running in Docker on `localhost:6379`
- FastAPI API started locally
- FastAPI worker started locally
- `MOCK_PUBSUB=true` because no local Pub/Sub emulator was running during verification

That means the frontend-facing API and SSE flow were verified live against Postgres and Redis, while the automatic Pub/Sub queue flow was intentionally bypassed for local startup.

## Quick start helper

You can use the helper script in this folder instead of typing the environment overrides each time:

```bash
./run_local.sh api
./run_local.sh worker
```

This script:

- creates `.venv` if needed
- copies `.env.example` to `.env` if needed
- starts the API or worker with `MOCK_PUBSUB=true`

## Exact local commands used

If you want to run the same way I verified it:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
env NODE_ENV=production PORT=3000 MOCK_PUBSUB=true USE_MOCK_VERTEX=true ./.venv/bin/python server.py
```

In a second terminal:

```bash
cd backend_fastapi
env NODE_ENV=production MOCK_PUBSUB=true USE_MOCK_VERTEX=true ./.venv/bin/python worker.py
```

## Local caveats

- Requests must include `tenant_id=dev-tenant` or `X-Tenant-ID: dev-tenant` when running in production mode.
- With `MOCK_PUBSUB=true`, events are ingested and streamed live, but the worker will not auto-consume Pub/Sub messages.
- Context generation can still be exercised locally by calling the processing function directly or by later enabling a Pub/Sub emulator.
- The machine used for verification had Python `3.9.6`, which works with the current code after compatibility fixes, but Python `3.10+` is still recommended because Google client libraries warn about `3.9`.

## Docker Compose

You can also start the full stack with:

```bash
docker compose up --build
```

This starts:

- Postgres
- Redis
- Pub/Sub emulator
- FastAPI API service
- FastAPI worker service

## Frontend compatibility

The frontend should work unchanged as long as `NEXT_PUBLIC_API_BASE_URL` points to this service, for example:

```bash
NEXT_PUBLIC_API_BASE_URL=http://localhost:3000
```
