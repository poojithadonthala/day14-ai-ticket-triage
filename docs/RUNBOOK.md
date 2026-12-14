# Runbook - AI Ticket Triage (Docker Compose)

This runbook covers local Docker Compose operations for the Day 14/Day 18 stack.
It is intentionally operational and does not include real secrets.

## Services and URLs

| Service | Container port | Host URL | Notes |
|---|---:|---|---|
| Frontend (Nginx + React) | 80 | http://localhost:8080 | Main UI entry point. Proxies API routes to backend/AI service. |
| Backend API (FastAPI) | 8000 | via http://localhost:8080 | Not published directly; use frontend proxy routes (e.g. `/health`, `/docs`). |
| AI service (Node/Express) | 3001 | via http://localhost:8080/api/* | Not published directly. |
| Jaeger UI | 16686 | http://localhost:16686 | Trace search/view UI. |
| Jaeger OTLP gRPC | 4317 | localhost:4317 | OTLP ingest for backend traces (also used inside Compose network). |
| PostgreSQL | 5432 | internal only | Not published to host; data persisted in `postgres_data` volume. |

## Prerequisites

- Docker Desktop / Docker Engine with Compose v2 (`docker compose`).
- A local `.env` file in the repository root (copy from `.env.example`) for Compose variable substitution.
- A local `backend/.env` file (copy from `backend/.env.example`) for backend secrets/config loaded by Compose `env_file`.
- Do **not** commit `.env` files or real credentials.

Minimum values to review before startup (use your own local values; do not paste real secrets into docs/tickets):
- Root `.env`: `SECRET_KEY`, `GROQ_API_KEY` (if using live AI triage), `POSTGRES_PASSWORD`.
- `backend/.env`: `SECRET_KEY`, `GROQ_API_KEY` (and any existing local settings already required by your setup).

Security/compose note: the Compose file currently passes `DATABASE_URL`/PostgreSQL credentials using `${POSTGRES_PASSWORD:-local-ticket-password}` for container wiring. Keep this aligned with the existing database credentials/volume. Do not rotate or replace the database password for an existing `postgres_data` volume unless you perform a coordinated, verified PostgreSQL credential migration.

## Startup

From the repository root:

```powershell
docker compose up --build -d
```

Check container status:

```powershell
docker compose ps
```

Expected state: `db` and `api` become `healthy`; `ai-service`, `jaeger`, and `web` become `running` (web depends on healthy api/ai-service).

## Health Checks

### Quick checks (PowerShell)

```powershell
# Frontend proxy -> FastAPI health
Invoke-WebRequest -UseBasicParsing http://localhost:8080/health | Select-Object StatusCode, Content

# Frontend proxy -> AI service health
Invoke-WebRequest -UseBasicParsing http://localhost:8080/api/health | Select-Object StatusCode, Content

# Jaeger UI
Invoke-WebRequest -UseBasicParsing http://localhost:16686 | Select-Object StatusCode
```

### Compose-native health/status

```powershell
docker compose ps
docker inspect --format='{{.Name}} {{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' $(docker compose ps -q)
```

If using PowerShell without `$(...)` command substitution, inspect by container name:

```powershell
docker compose ps --format json
```

### API smoke check (optional)

Open Swagger through the frontend proxy:

- http://localhost:8080/docs

## Logs

Follow all logs:

```powershell
docker compose logs -f
```

Follow a specific service:

```powershell
docker compose logs -f api
docker compose logs -f ai-service
docker compose logs -f web
docker compose logs -f db
docker compose logs -f jaeger
```

Last 100 lines:

```powershell
docker compose logs --tail=100 api
```

### Triage metrics log (JSONL)

The FastAPI triage endpoint appends metrics to `LOG_PATH` configured in `backend/app/triage.py`:

- Default path: `backend/logs/triage_metrics.jsonl` (resolved relative to `backend/app/triage.py`; in the container this is `/app/logs/triage_metrics.jsonl`).

This file is inside the API container filesystem (not a named volume). It is suitable for local inspection and daily reporting, but it is not durable across container recreation. For durable long-term metrics, use an external log/metrics pipeline (out of scope for this lab).

Inspect recent metrics records:

```powershell
docker compose exec api sh -c "tail -n 20 /app/logs/triage_metrics.jsonl"
```

Copy metrics out for local reporting:

```powershell
docker compose cp api:/app/logs/triage_metrics.jsonl ./triage_metrics.jsonl
```

## Jaeger Access (Traces)

1. Open http://localhost:16686.
2. Select service `ai-ticket-triage-api`.
3. Find traces after making an authenticated `POST /ai/triage` request.

For trace generation details and screenshots checklist, see `docs/DAY18_OPENTELEMETRY.md`.

## Daily Observability Report

The report script summarizes existing triage JSONL metrics for one UTC day.

Script:

```powershell
python backend/scripts/daily_triage_report.py --date 2026-12-14
```

Options:

```powershell
python backend/scripts/daily_triage_report.py --help
python backend/scripts/daily_triage_report.py --date YYYY-MM-DD --log-path path\to\triage_metrics.jsonl
```

The script reports:
- request count
- errors/fallbacks (`manual_triage=true` records)
- average latency
- input/output/total tokens
- estimated daily LLM cost (estimate only)

Cost estimate configuration (optional; no provider pricing is hardcoded):

```powershell
$env:TRIAGE_INPUT_COST_PER_MILLION_USD="0.15"
$env:TRIAGE_OUTPUT_COST_PER_MILLION_USD="0.60"
python backend/scripts/daily_triage_report.py --date 2026-12-14
```

If cost env vars are not set, the report prints token totals and marks cost as unavailable/estimate-not-configured.

## Restart

Restart all services:

```powershell
docker compose restart
```

Restart one service:

```powershell
docker compose restart api
docker compose restart ai-service
docker compose restart web
```

Rebuild after code changes:

```powershell
docker compose up --build -d
```

## Safe Shutdown

Stop containers but keep containers/networks/volumes:

```powershell
docker compose stop
```

Stop and remove containers/network (keeps named volumes):

```powershell
docker compose down
```

## Data Safety Warning (Important)

**Do NOT run:**

```powershell
docker compose down -v
```

`-v` removes named volumes, including `postgres_data` (PostgreSQL data) and `ai_logs`. This can permanently delete existing ticket data.

Use `docker compose down` (without `-v`) for normal teardown.

## Troubleshooting

### API not healthy
- Check logs: `docker compose logs --tail=200 api`
- Confirm DB is healthy: `docker compose ps`
- Confirm `backend/.env` exists and contains required keys.
- Confirm migrations can run (API container runs `alembic upgrade head` on startup).

### Triage returns manual fallback
- Check `GROQ_API_KEY` is set in the environment used by Compose/backend.
- Check API logs for `llm.failed` events.
- Verify `/health` is OK and Jaeger shows error spans (if provider call attempted).

### Frontend loads but API calls fail
- Check `docker compose logs --tail=200 web api ai-service`.
- Confirm `web` depends on healthy `api` and `ai-service`.
- Verify proxy paths in `frontend/nginx.conf` match the request.

### Jaeger UI has no traces
- Confirm Jaeger is running: `docker compose ps`.
- Confirm API env has `OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger:4317`.
- Make an authenticated request to `POST /ai/triage` (see `docs/DAY18_OPENTELEMETRY.md`).
- If `GROQ_API_KEY` is missing, HTTP spans may appear but no `groq.llm.call` child span is created.

### Port conflict
- If `8080`, `16686`, or `4317` is already in use, stop the conflicting process or adjust Compose port mappings locally (do not commit accidental environment-specific changes).

### "Secret"/credential issues
- Never print secret values in logs/screenshots.
- Do not overwrite `backend/.env` with placeholders.
- If credentials were exposed, rotate them outside this runbook and update local env files securely.
