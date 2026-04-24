# FastAPI System Design

This document summarizes the design choices for the FastAPI implementation in `backend_fastapi/`.

---

## 1. Service boundaries

The system is intentionally split into two deployable processes:

- API service: handles ingestion, reads, SSE, and cache-backed queries
- Worker service: consumes async jobs and generates user context

This separation allows the frontend-facing request path to stay responsive while the more expensive LLM workflow runs independently.

---

## 2. Data flow

### Event ingestion

1. Client sends an event to `POST /api/v1/events`.
2. The API validates payload shape and resolves the tenant.
3. The event is inserted into Postgres with unique `event_id` idempotency.
4. If accepted, the API:
   - publishes the event to Redis for realtime SSE
   - publishes a Pub/Sub job for async context processing
   - optionally triggers the BigQuery stub hook

### Context generation

1. Worker receives a Pub/Sub message for a tenant/user pair.
2. Worker attempts a Redis per-user lock.
3. Worker loads recent events from Postgres.
4. Worker generates context using Vertex AI or a local heuristic fallback.
5. Worker UPSERTs `user_contexts` in Postgres.
6. Worker refreshes Redis cache and publishes a `context_updates` event.

---

## 3. Storage responsibilities

### Postgres

- system of record for ingested events
- system of record for generated user context
- idempotency enforcement through unique `event_id`

### Redis

- SSE pub/sub fan-out via `realtime_events`
- context cache via `ctx:{tenant}:{user}`
- worker cooldown tracking via `agg:{tenant}:{user}`
- distributed lock via `lock:{tenant}:{user}`

### Pub/Sub

- decouples ingestion from expensive LLM processing
- supports horizontal worker scaling

---

## 4. API compatibility

The FastAPI implementation preserves the same public route contract expected by the frontend:

- `POST /api/v1/events`
- `POST /api/v1/events/batch`
- `GET /api/v1/events/stream`
- `GET /api/v1/users/{user_id}/events`
- `GET /api/v1/users/{user_id}/context`

It also exposes `/api/...` aliases for compatibility with alternate frontend calls.

---

## 5. Failure model

- Accepted events are durable once committed to Postgres.
- User context is eventually consistent, not transactionally coupled to the ingest request.
- Worker failures trigger Pub/Sub retries up to the current delivery threshold.
- If context generation fails repeatedly, the event remains stored and a later event can trigger a fresh processing attempt.

---

## 6. Horizontal scaling

### API on Cloud Run

- stateless service
- can scale horizontally behind shared Postgres and Redis
- SSE means concurrency should be tuned lower than a pure REST API

### Worker on Cloud Run

- stateless consumer process
- can scale horizontally across Pub/Sub backlog
- Redis per-user locks prevent most duplicate concurrent work for the same user

---

## 7. Verification notes

### N+1 query risk

This implementation avoids classic ORM graph-loading N+1 behavior because it performs direct repository queries rather than nested relational lazy-loading. The main scaling risk is repeated per-user request patterns at the application level rather than hidden ORM joins.

### Consistency if worker fails mid-process

The system stores the raw event before the async job runs. That means a worker failure can delay derived context generation, but it does not lose the accepted source event. Context writes happen only after successful generation, so the database never stores a partially written persona payload.
