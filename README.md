# AI-Powered Support Ticket Triage

**Module:** FS06 | **Week:** 3 | **Day:** 14  
**Activity:** Practical Lab – AI Triage with Human Override

## 1. Project Overview

This project adds AI-assisted ticket triage to a support ticket management application.

When an employee creates a support ticket, the system analyzes its title and description and suggests:

- Category
- Priority
- A suggested reply

The support agent can review, edit, or override the AI-generated category and priority before creating the ticket.

The AI output is a recommendation, not an automatic decision. Human review remains part of the workflow.

## 2. Objectives

- Generate structured AI triage suggestions.
- Validate AI responses using Pydantic.
- Maintain a version-controlled prompt.
- Add timeout, retry, and manual fallback handling.
- Mask email addresses and phone numbers before sending ticket text to the AI provider.
- Allow users to accept or override AI suggestions.
- Evaluate performance using 20 synthetic tickets.
- Record latency and token usage.

## 3. Features

| Feature | Implementation |
|---|---|
| AI category prediction | FastAPI triage endpoint |
| Priority prediction | Structured AI response |
| Suggested reply | Editable reply draft |
| Output validation | Pydantic schema |
| Prompt management | `backend/prompts/triage_prompt.txt` |
| Timeout and retry | Backend AI integration |
| Manual fallback | Default manual-triage response |
| PII masking | Email and phone masking |
| Authentication | JWT |
| Human override | Editable frontend fields |
| Evaluation | 20 synthetic tickets |
| Metrics | JSONL logs and evaluation CSV |

## 4. Architecture

```text
                 React Frontend
                  localhost:5173
                        |
             -----------------------
             |                     |
       FastAPI Backend        Node AI Service
       127.0.0.1:8001         localhost:3001
             |                     |
       /ai/triage          /api/suggestions/log
             |
       PII Masking
             |
       Prompt + Schema
             |
       Groq AI Provider
             |
       Structured Suggestion
             |
       Human Review / Override
             |
       Ticket Creation
             |
       SQLite Database


Technology Stack
Frontend
- React
- TypeScript
- Vite
Backend
- Python
- FastAPI
- Pydantic
- SQLAlchemy
- Alembic
- SQLite
- JWT authentication
AI integration
- OpenAI-compatible Python SDK
- Groq API
- Model: openai/gpt-oss-120b
Additional service
- Node.js
- Express
- TypeScript
- Vercel AI SDK
- Zod
5. Repository Structure
day14-ai-ticket-triage/
|
|-- backend/
|   |-- app/
|   |   |-- auth.py
|   |   |-- database.py
|   |   |-- main.py
|   |   |-- models.py
|   |   |-- schemas.py
|   |   |-- triage.py
|   |   |-- rate_limit.py
|   |   |-- errors.py
|   |
|   |-- migrations/
|   |-- tests/
|   |-- prompts/
|   |   |-- triage_prompt.txt
|   |
|   |-- scripts/
|   |   |-- evaluate_triage.py
|   |
|   |-- evaluation_results/
|   |   |-- triage_evaluation.csv
|   |   |-- triage_evaluation_summary.json
|   |
|   |-- requirements.txt
|   |-- alembic.ini
|   |-- seed.py
|   |-- .env.example
|
|-- frontend/
|   |-- src/
|   |-- public/
|   |-- package.json
|
|-- ai-service/
|   |-- src/
|   |-- package.json
|   |-- .env.example
|
|-- docs/
|-- .gitignore
|-- README.md


6. AI Triage Implementation
Endpoint
POST /ai/triage

The endpoint requires JWT authentication.

Example request:
{
  "title": "Unable to access email",
  "description": "The email application rejects my login."
}


The backend processes the request as follows:
1. Receives the ticket title and description.
2. Masks email addresses and phone numbers.
3. Loads the version-controlled triage prompt.
4. Sends the sanitized input to the AI provider.
5. Requests a structured JSON response.
6. Validates the output using Pydantic.
7. Returns the suggestion and execution metadata.
Structured Output
The response contains:
- category
- priority
- suggested_reply
- manual_triage
- latency_ms
- prompt_tokens
- completion_tokens
- model
- pii_masked
Supported categories:
- Account Access
- Hardware
- Software
- Network
- Email
- Other
Supported priorities:
- Low
- Medium
- High
Prompt Management
The prompt is stored separately in:

backend/prompts/triage_prompt.txt

This keeps AI instructions version-controlled and easier to review, evaluate, and improve.
7. Reliability and Error Handling
The backend implements:
- 15-second AI request timeout.
- One manual retry after a failed attempt.
- Structured response validation.
- Manual-triage fallback when AI processing fails.
- Safe fallback category and priority values.
The fallback response uses:
- Category: Other
- Priority: Medium
- A generic suggested reply
- manual_triage: true
The frontend can therefore retain a manual review workflow when AI assistance is unavailable.

Evaluation note: No fallback activations occurred during the 20-ticket evaluation. The fallback implementation was not independently failure-tested as part of that evaluation.
8. Security and Privacy
Authentication
The FastAPI application uses JWT authentication for protected endpoints.

Users register and log in using their email address and password.
PII Masking
Before sending ticket content to the AI provider, the backend masks:
- Email addresses
- Phone numbers
A separate Swagger test returned pii_masked: true.

The 20-ticket evaluation used synthetic data and did not measure masking accuracy across a separate PII test dataset.
Secrets
API keys and authentication secrets are stored in local .env files.

These files must never be committed to GitHub.

Use .env.example as the configuration template.
9. Human-in-the-Loop Workflow
The React ticket form requests AI triage from FastAPI.

The UI displays the suggested category, priority, and reply.

The support agent can:
1. Review the AI suggestion.
2. Change the category.
3. Change the priority.
4. Edit the suggested reply.
5. Submit the ticket using the selected category and priority.
The final ticket uses the human-selected values.

The suggested reply is an editable draft. It is not saved to the ticket database or automatically sent to the requester.

The Node service records suggestion acceptance and override decisions.
10. Installation and Prerequisites
Install:
- Python 3.10 or later
- Node.js and npm
- Git
- A Groq API key
Use three separate PowerShell terminals to run the services.
10.1 Backend Setup
cd backend

py -m venv .venv
.\.venv\Scripts\Activate.ps1

python -m pip install -r requirements.txt

Copy-Item .env.example .env


Open backend/.env and configure:
SECRET_KEY=your-long-random-secret
GROQ_API_KEY=your-groq-api-key


Apply database migrations:
alembic upgrade head


Start the backend:
uvicorn app.main:app --reload --host 127.0.0.1 --port 8001


Backend documentation:

http://127.0.0.1:8001/docs

Health check:

http://127.0.0.1:8001/health
10.2 Frontend Setup
Open another terminal:
cd frontend

npm install
npm run dev


Open:

http://localhost:5173

The frontend API configuration currently points to:

http://127.0.0.1:8001
10.3 Node AI Service Setup
Open a third terminal:
cd ai-service

npm install

Copy-Item .env.example .env


Configure ai-service/.env:
GROQ_API_KEY=your-groq-api-key
PORT=3001
FRONTEND_URL=http://localhost:5173


Start the service:
npm run dev


The service runs on:

http://localhost:3001
11. Application Usage
1. Start all three services.
2. Open the React frontend.
3. Register a new account.
4. Log in.
5. Open the ticket creation form.
6. Enter a ticket title and description.
7. Request AI triage.
8. Review the suggested category and priority.
9. Edit the fields if necessary.
10. Submit the ticket.
The application uses JWT authentication for protected ticket and triage operations.
12. API Testing
Open FastAPI Swagger:

http://127.0.0.1:8001/docs

Important endpoints:
Method    Endpoint    Purpose
POST    /register    Register account
POST    /token    Obtain JWT token
GET    /health    Health check
POST    /ai/triage    Generate AI triage
POST    /tickets    Create ticket
GET    /tickets    List tickets

For protected endpoints, authorize using the JWT access token.
13. Automated Testing
The existing backend regression test suite was executed after the implementation changes.

Result: 33 tests passed.

One Starlette deprecation warning was reported.

Run the tests:
cd backend
pytest -q


Frontend TypeScript validation:
cd frontend
npm run typecheck


Frontend production build:
npm run build


Node TypeScript validation:
cd ai-service
npm run typecheck


The 33 backend tests are the existing regression suite. They should not be interpreted as 33 dedicated AI triage tests.
14. AI Evaluation Methodology
A separate evaluation script tested 20 synthetic support tickets.

Script:

backend/scripts/evaluate_triage.py

The evaluation compared the predicted category against the expected category.

It also checked whether the returned structure was valid and recorded:
- Category correctness
- Structured output validity
- Latency
- Prompt tokens
- Completion tokens
- Manual fallback status
- PII masking metadata
- Errors
Evaluation files:
- backend/evaluation_results/triage_evaluation.csv
- backend/evaluation_results/triage_evaluation_summary.json
15. Evaluation Results
Metric    Observed Result    Target
Synthetic tickets    20    20
Correct categories    19/20    At least 80%
Category accuracy    95%    At least 80%
Valid structured outputs    20/20    At least 95%
Structured reliability    100%    At least 95%
Average latency    1413.01 ms    Recorded
Prompt tokens    5428    Recorded
Completion tokens    5013    Recorded
Total tokens    10441    Recorded
Failed requests    0    0 preferred
Manual fallback activations    0    Recorded

Interpretation
Category accuracy: 95%

The AI predicted the expected category correctly for 19 out of 20 synthetic tickets. This exceeds the minimum target of 80%.

Structured output reliability: 100%

All 20 responses passed the evaluation script's structured-output validation. This exceeds the minimum target of 95%.

Average latency: 1413.01 ms

The average measured response time was approximately 1.41 seconds for the evaluation dataset.

Token usage: 10,441 total tokens

The evaluation recorded 5,428 prompt tokens and 5,013 completion tokens.

Failed requests: 0

All 20 evaluation requests completed successfully.

Manual fallback activations: 0

No evaluation request required manual fallback. This means the fallback path was not exercised by this evaluation.
Misclassified Ticket
One ticket was classified incorrectly:
- Expected category: Other
- Predicted category: Hardware
- Ticket: Request office access card
This result shows that context-specific categories may require prompt refinement or a more representative evaluation dataset.
16. Limitations
- Evaluation used 20 synthetic tickets; a larger real-world test set is needed.
- The fallback path was implemented but not independently verified through a forced provider failure.
- PII masking was checked separately, but masking accuracy was not measured across a dedicated dataset.
- The suggested reply remains a draft and is not automatically sent.
- AI output may still require human correction.
- Latency and token usage can vary depending on provider load and input size.
- Groq was used as the actual AI provider.
Provider Approval Note
The course instructions list OpenAI, Anthropic, and Azure OpenAI as approved provider options. This implementation uses the OpenAI-compatible SDK with Groq as the provider.

The SDK compatibility does not make Groq an OpenAI provider. Confirm that Groq is accepted by the track lead before final assessment submission.
17. Future Improvements
- Expand evaluation to a larger and more diverse ticket dataset.
- Add dedicated automated tests for timeout, retry, fallback, and PII masking.
- Compare different AI models and prompts.
- Measure category accuracy by category and priority.
- Add confidence scores and review thresholds.
- Improve monitoring and cost tracking.
- Add configurable provider selection.
18. Learning Outcomes
This practical demonstrates:
- Integrating an LLM into a full-stack application.
- Designing structured AI outputs with Pydantic.
- Managing prompts in version control.
- Implementing timeout, retry, and fallback behavior.
- Applying basic PII masking before external AI requests.
- Connecting React interfaces to authenticated APIs.
- Designing human-in-the-loop AI workflows.
- Evaluating model outputs with a synthetic dataset.
- Recording latency and token usage.
- Interpreting evaluation results and identifying limitations.
19. Final Assessment Summary
The implementation demonstrates an AI-assisted ticket triage workflow with human review and override.

The 20-ticket evaluation achieved:
- 95% category accuracy.
- 100% structured-output reliability.
- Zero failed evaluation requests.
The implementation also includes JWT authentication, PII masking, timeout and retry handling, a manual fallback response, frontend integration, and token/latency measurement.

The evaluation results support the effectiveness of the implemented triage workflow on the tested synthetic dataset. Further failure-path and privacy testing is required before treating it as production-ready.

## 20. Day 18 (FS10) Deployment and Observability Addendum

This addendum documents the Docker Compose deployment, CI, and observability work added after the original Day 14 lab. The Day 14 application behavior, evaluation results, and data model remain unchanged.

### Architecture (Docker Compose)

```text
Browser
  |
  +--> http://localhost:8080  (Nginx / React frontend container: web)
          |
          +--> /api/*  ------------------------------> ai-service (Node/Express, :3001)
          |                                              - /api/health
          |                                              - /api/suggestions
          |                                              - /api/suggestions/log (JSONL)
          |                                              - /api/chat (streaming)
          |
          +--> /health, /docs, /token, /tickets, /ai/*, /chat, ...
          |        ----------------------------------> api (FastAPI, :8000)
          |                                              - JWT auth + ticket APIs
          |                                              - /ai/triage (Groq, PII masking, fallback)
          |                                              - OpenTelemetry spans + JSON logs
          |                                              - triage metrics JSONL (LOG_PATH)
          |                                              |
          |                                              +--> PostgreSQL (db, :5432, internal)
          |                                              |      volume: postgres_data
          |                                              |
          |                                              +--> Jaeger OTLP gRPC (jaeger:4317)
          |
          +--> static SPA assets

Jaeger UI: http://localhost:16686 (receives OTLP traces from api)
```

### Compose Services / URLs

| Service | URL / Port | Purpose |
|---|---|---|
| `web` (frontend + Nginx proxy) | http://localhost:8080 | UI entry point; proxies API and AI-service routes |
| `api` (FastAPI) | internal `:8000` (proxied via `web`) | Ticket API, auth, `/ai/triage`, `/chat` |
| `ai-service` (Node) | internal `:3001` (proxied via `web` as `/api/*`) | AI suggestions/chat logging service |
| `db` (PostgreSQL 16) | internal `:5432` | Persistent ticket DB (`postgres_data` volume) |
| `jaeger` | http://localhost:16686 (UI), `localhost:4317` (OTLP gRPC) | Trace collection and inspection |

Health checks:
- Frontend proxy -> API: `http://localhost:8080/health`
- Frontend proxy -> AI service: `http://localhost:8080/api/health`
- Jaeger UI: `http://localhost:16686`

### Startup (Docker)

```powershell
# from repo root
Copy-Item .env.example .env            # local only; do not commit
Copy-Item backend/.env.example backend/.env  # local only; do not overwrite existing real env
docker compose up --build -d
docker compose ps
```

See `docs/RUNBOOK.md` for full startup/health/logs/restart/troubleshooting/safe-shutdown instructions.

### CI (GitHub Actions)

Workflow: `.github/workflows/ci.yml`

Triggers:
- `push` to `main`
- `pull_request` to `main`

Jobs:
- **Frontend Lint and Build**: `npm ci`, `npm run lint`, `npm run build` (`frontend/`)
- **Backend Lint and Tests**: install deps + Ruff, run `ruff check .`, run `python -m pytest` (`backend/`)
- **AI Service Typecheck**: `npm ci`, `npm run typecheck` (`ai-service/`)
- **Docker Builds**: builds Docker images for `backend`, `ai-service`, and `frontend` after checks pass

CI uses placeholder secrets only (for example `ci-placeholder-groq-key`, `ci-test-secret-key-not-for-production`) and does not require real provider credentials.

### Observability

#### Traces / Logs (OpenTelemetry + Jaeger)
- Backend tracing/logging setup: `backend/app/observability.py`
- LLM span instrumentation: `backend/app/triage.py` (`groq.llm.call`)
- Runbook/details: `docs/DAY18_OPENTELEMETRY.md`
- Jaeger UI: http://localhost:16686 (service `ai-ticket-triage-api`)

#### Daily triage metrics report (JSONL)
- Metrics source: `backend/app/triage.py` appends JSONL records to `LOG_PATH`.
- Default `LOG_PATH`: `backend/logs/triage_metrics.jsonl` (inside backend working directory/container filesystem).
- Report script: `backend/scripts/daily_triage_report.py`

Example:

```powershell
python backend/scripts/daily_triage_report.py --date 2026-12-14
python backend/scripts/daily_triage_report.py --date 2026-12-14 --log-path path\to\triage_metrics.jsonl
```

The report summarizes request count, errors/fallbacks (`manual_triage=true`), average latency, input/output/total tokens, and **estimated** daily LLM cost.

Cost estimate configuration (optional, no provider pricing hardcoded):
- `TRIAGE_INPUT_COST_PER_MILLION_USD`
- `TRIAGE_OUTPUT_COST_PER_MILLION_USD`

If these env vars are not set, the script reports token/latency/request metrics and marks cost as unavailable (estimate not configured).

### Secrets and Security Notes

- Do not commit `.env` files or real API keys/passwords.
- `.env.example` files contain placeholders only.
- Compose loads backend runtime config from `backend/.env` (`env_file`) and also uses root `.env` values for Compose interpolation.
- Existing PostgreSQL volume is `postgres_data` (named volume). **Do not run `docker compose down -v`** because it removes volumes and can delete data.
- The Compose file currently wires `POSTGRES_PASSWORD` into both the `db` container and the API `DATABASE_URL` default. Changing this password for an existing database volume requires a coordinated PostgreSQL credential migration; do not rotate it casually.
- Remaining limitation: secrets are still provided via local env files / environment variables (no secret manager/Vault integration), and the triage JSONL log is stored on the container filesystem by default (not a durable external observability backend).
