# Market Intelligence Backend (Python + MongoDB)

Production-leaning backend for async market intelligence jobs:

- Competitor discovery + extraction + normalization
- Canonical product dedupe + similarity scoring
- Social buzz ingestion (official Reddit + YouTube APIs)
- Insights + trends endpoints with evidence links
- Job progress, partial failures, retry, and admin controls

MongoDB is the primary datastore.

## Implemented phases (current)

### Phase 1: Foundation hardening
- FastAPI app lifecycle + startup validation
- Environment-driven config with strict validation
- Dual LLM provider support: `OpenAI` or `Azure OpenAI` (`this or that`)
- Auth middleware finalized (API key or bearer token, read/write policy)
- Docker + docker compose + make targets
- Readiness and metrics endpoints

### Phase 2: Crawler + extraction quality
- Domain policy support (allowlist/blocklist)
- Per-domain rate limiting
- Retry/backoff on fetcher
- HTML snapshot persistence in Mongo
- Parser plugin architecture (`default`, `apparel`)

### Phase 3: Data quality + similarity
- Canonicalization stage added to pipeline
- Canonical product model persisted in Mongo
- Stronger dedupe by canonical key
- Unit normalization utilities (`g/kg/ml/l/oz/lb/fl oz`)

### Phase 4: Insights + trends reliability
- Improved insights payload with citations
- Trend windows (`last_7_days`, `last_30_days`)
- Evidence links included in insights/trends output

### Phase 5: Ops + production readiness (foundation)
- Queue backend abstraction: `inprocess` or `redis`
- External Redis worker process (`python -m app.workers.redis_worker`)
- Retry with exponential backoff via delayed queue
- Dead-letter queue for exhausted retries
- Prometheus metrics endpoint
- Admin source controls endpoint (enable/disable ecom/social/reddit/youtube)
- Retry workflow improved (`from_stage` + failed-source-first retry)
- Smoke load script added

### Phase 6: Pilot UAT
- Ready to start with real data validation cycles; runbook/checklist section included below.

---

## API overview

Base prefix: `/api/v1`

### Health
- `GET /health`
- `GET /ready`
- `GET /metrics`

### Jobs
- `POST /jobs`
- `GET /jobs/{jobId}`
- `GET /jobs/{jobId}/progress`
- `POST /jobs/{jobId}/retry`
- `GET /jobs/{jobId}/competitors`
- `GET /jobs/{jobId}/social`
- `GET /jobs/{jobId}/insights`
- `GET /jobs/{jobId}/trends`

### Admin
- `GET /admin/sources`
- `POST /admin/sources`

---

## Pipeline stages

1. `query_expansion`
2. `ecommerce_discovery`
3. `extraction_normalization`
4. `canonicalization`
5. `similarity_scoring`
6. `insights_matrix`
7. `social_search`
8. `trends_timeline`

---

## Environment setup

Copy:
```bash
cp .env.example .env
```

### LLM provider mode

Set one of:
- `LLM_PROVIDER=openai` and `OPENAI_API_KEY=...`
- `LLM_PROVIDER=azure` and `AZURE_OPENAI_*`
- `LLM_PROVIDER=auto` (prefers Azure if configured, else OpenAI, else fallback)
- `LLM_PROVIDER=disabled` (heuristic fallback only)

### MongoDB
Required:
- `MONGO_URI`
- `MONGO_DB`

---

## Run locally

### Option A: native
```bash
make install
make run
```

### Option B: docker compose
```bash
docker compose up --build -d
```

Scale workers:
```bash
docker compose up --scale worker=3 -d
```

Swagger:
- `http://localhost:8000/docs`

---

## Useful commands

```bash
make test
make lint
make load-smoke
make run-worker
```

---

## Queue/worker mode

For distributed mode set:
- `QUEUE_BACKEND=redis`
- `REDIS_URL=redis://...`

API only enqueues jobs. Worker processes consume from Redis and execute stages.
Retry/dead-letter behavior is controlled by:
- `WORKER_RETRY_MAX_ATTEMPTS`
- `WORKER_RETRY_BASE_DELAY_SECONDS`
- `WORKER_RETRY_MAX_DELAY_SECONDS`
- `REDIS_*_QUEUE_KEY`

---

## UAT checklist (Phase 6)

1. Validate top 50 competitor rows for 3 categories (accuracy + duplicates)
2. Validate social relevance for 3 prompts
3. Validate insights citations map to real evidence URLs
4. Validate partial-failure UI behavior using forced blocked domains
5. Validate nightly run + on-demand run coexistence
6. Signoff on output quality thresholds

---

## Notes

- Mongo collections include: `jobs`, `job_events`, `competitors`, `canonical_products`, `social_items`, `html_snapshots`, `insights`, `trends`, `source_controls`.
- Queue backend can run `inprocess` today; `redis` mode is wired for distributed rollout.
