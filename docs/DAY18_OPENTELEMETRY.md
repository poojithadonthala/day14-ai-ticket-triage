# Day 18 - FS10 OpenTelemetry Observability

This document describes the OpenTelemetry observability setup for the Ticket
Management API. It covers traces, spans, metrics and logs, the collection
pipeline, how to inspect traces in Jaeger, and the evidence required to prove
that the implementation works.

## 1. Core concepts

### Traces and spans

A **trace** represents one end-to-end request. It is made of **spans**, which
are timed operations with a name, start/end time, status and attributes. Spans
form a parent/child tree, so a slow HTTP request can be broken down into the
work it performed.

The backend emits these spans:

| Span | Kind | Purpose |
| --- | --- | --- |
| `POST /ai/triage` (or the equivalent FastAPI HTTP span name) | Server | The authenticated HTTP request handled by FastAPI. |
| `groq.llm.call` | Internal (child) | The actual Groq chat completion request. |

`groq.llm.call` is a child of the HTTP server span and records:

| Attribute | Example | Notes |
| --- | --- | --- |
| `gen_ai.system` | `groq` | GenAI provider. |
| `gen_ai.request.model` | `openai/gpt-oss-120b` | Requested model. |
| `gen_ai.usage.input_tokens` | `812` | Added only when Groq returns usage data. |
| `gen_ai.usage.output_tokens` | `143` | Added only when Groq returns usage data. |
| `llm.latency_ms` | `624.31` | Measured around the provider request. |
| `error.type` | `APIConnectionError` | Added only on provider failures. |

Provider failures set the span status to `ERROR`. Failed attempts are retried
once, exactly as before; a fallback manual-triage response is still returned
when the provider keeps failing.

No prompts, ticket titles/descriptions, model responses, API keys or user PII
are written to spans or logs.

### Metrics

Metrics are aggregated numeric measurements (counters, gauges, histograms).
This project already appends per-request triage metrics to
`backend/logs/triage_metrics.jsonl` (latency, token counts, category, priority).
OpenTelemetry traces provide per-request detail; the JSONL file remains the
lightweight metrics/analytics record used by the existing triage evaluation
scripts.

### Logs

Logs are JSON records. Each record contains:

```json
{
  "timestamp": "2026-01-15T10:20:30.123Z",
  "severity": "INFO",
  "service": "ai-ticket-triage-api",
  "event": "llm.completed",
  "model": "openai/gpt-oss-120b",
  "latency_ms": 624.31,
  "prompt_tokens": 812,
  "completion_tokens": 143,
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7"
}
```

`trace_id` and `span_id` are present when the log is emitted inside an active
span, which lets you jump from a log line to the matching Jaeger trace.

Safe events:

- `triage.started` - triage request accepted (model only).
- `llm.completed` - provider call succeeded (latency and, when available,
  token counts).
- `llm.failed` - provider call failed (attempt, error class name, latency).

## 2. Collection pipeline

```text
FastAPI request
  -> FastAPI instrumentation creates the HTTP server span
     -> triage.py creates the groq.llm.call child span
        -> OTLP gRPC exporter (http://jaeger:4317)
           -> Jaeger all-in-one collector
              -> Jaeger in-memory trace store
                 -> Jaeger UI at http://localhost:16686
```

Configuration is defined in three places:

- `backend/app/main.py` calls `configure_logging()` and `configure_tracing(app)`.
- `backend/app/observability.py` configures the JSON formatter, the
  `TracerProvider`, the OTLP gRPC exporter and the `service.name`
  (`ai-ticket-triage-api`).
- `docker-compose.yml` runs `jaegertracing/all-in-one:1.62.0`, exposes the UI on
  `16686` and OTLP gRPC on `4317`, and sets:
  - `OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger:4317`
  - `OTEL_EXPORTER_OTLP_PROTOCOL=grpc`
  - `OTEL_SERVICE_NAME=ai-ticket-triage-api`

The API container waits for both PostgreSQL and Jaeger to start. Only the
Jaeger UI and OTLP gRPC ports are published; unnecessary Jaeger ports are not
exposed.

## 3. Start the stack

```bash
docker compose up --build -d
docker compose ps
```

Open the Jaeger UI:

```text
http://localhost:16686
```

In the left panel, select the service **ai-ticket-triage-api** and press
**Find Traces**.

## 4. Generate a trace with authenticated POST /ai/triage

The web container proxies API routes on port `8080`. Register a user, obtain a
JWT, then call triage:

```bash
# 1. Register (skip if the user already exists)
curl -s -X POST http://localhost:8080/register \
  -H "Content-Type: application/json" \
  -d '{"name":"Observability Demo","email":"otel-demo@example.com","password":"StrongPass123!"}'

# 2. Log in and capture the token
TOKEN=$(curl -s -X POST http://localhost:8080/token \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=otel-demo@example.com&password=StrongPass123!" \
  | python -c "import json,sys; print(json.load(sys.stdin)['access_token'])")

# 3. Call triage (requires GROQ_API_KEY in the environment for a real LLM span)
curl -s -X POST http://localhost:8080/ai/triage \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"title":"VPN connection fails","description":"The VPN client cannot connect from the office network."}'
```

PowerShell equivalent for the token step:

```powershell
$tokenResponse = Invoke-RestMethod -Method Post -Uri http://localhost:8080/token `
  -ContentType "application/x-www-form-urlencoded" `
  -Body @{ username = "otel-demo@example.com"; password = "StrongPass123!" }
$headers = @{ Authorization = "Bearer $($tokenResponse.access_token)" }
Invoke-RestMethod -Method Post -Uri http://localhost:8080/ai/triage `
  -Headers $headers -ContentType "application/json" `
  -Body '{"title":"VPN connection fails","description":"The VPN client cannot connect from the office network."}'
```

Notes:

- If `GROQ_API_KEY` is not configured, the endpoint still succeeds with a
  manual-triage response and the HTTP span is created, but there is no
  `groq.llm.call` child span because no provider request is made.
- To exercise the provider failure path, temporarily use an invalid
  `GROQ_API_KEY`. The response remains a manual-triage fallback and the
  `groq.llm.call` spans have `ERROR` status.

## 5. Verify a trace in Jaeger

1. Open <http://localhost:16686>.
2. Select service **ai-ticket-triage-api**.
3. Set the operation filter to `POST /ai/triage` (the exact FastAPI span name
   may include an HTTP suffix depending on the instrumentor version).
4. Open the newest trace.
5. Confirm the trace contains:
   - the HTTP server span for `POST /ai/triage`;
   - a nested child span named `groq.llm.call`;
   - `gen_ai.system=groq`;
   - `gen_ai.request.model=openai/gpt-oss-120b`;
   - `gen_ai.usage.input_tokens` and `gen_ai.usage.output_tokens`;
   - `llm.latency_ms`;
   - status `OK` for successful calls or `ERROR` for failed calls.

Structured logs can be inspected with:

```bash
docker compose logs api | tail -n 50
```

Each line should be a single JSON object with `timestamp`, `severity`,
`service`, `event` and, when inside a span, `trace_id`/`span_id`.

## 6. Required evidence screenshots

Capture and store the following screenshots in the Day 18 submission:

1. **Jaeger service list** showing `ai-ticket-triage-api`.
2. **Trace search results** for `ai-ticket-triage-api` after an authenticated
   `POST /ai/triage` request.
3. **Trace detail view** showing the HTTP span and the nested `groq.llm.call`
   child span.
4. **`groq.llm.call` span attributes** showing `gen_ai.system`,
   `gen_ai.request.model`, token usage and `llm.latency_ms`.
5. **Provider failure trace** (optional but recommended) showing an
   `ERROR` status on `groq.llm.call` while the API still returns the manual
   fallback response.
6. **Structured JSON logs** from `docker compose logs api`, including a
   `trace_id` and `span_id` that match the Jaeger trace.
7. **Validation output** for `python -m pytest` and
   `docker compose config --quiet`.

Screenshots must not show API keys, full tickets, prompts, model responses or
personal data. Use synthetic ticket content only.

## 7. Local (non-Docker) notes

Tracing is enabled by default and exports to `http://jaeger:4317`. For a local
Jaeger instance, override the endpoint:

```bash
export OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317
```

Set `OTEL_SDK_DISABLED=true` only for tooling that needs to avoid exporting
spans (the pytest suite does this and registers an in-memory exporter instead).
