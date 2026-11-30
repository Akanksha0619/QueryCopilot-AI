# Multi-Agent Voice & Code Generation Platform

Describe what you need by text or voice, choose **SQL** or **Python**, and one Super Agent returns code that has
passed static validation. Review and edit it in Monaco; Python can run in an isolated gVisor sandbox, and SQL can run against synthetic test data.

> **Status: not yet verified end to end.** Frontend lint, typecheck, tests, and production build pass. Backend dependencies and a working Docker/gVisor runtime were unavailable here, so backend and sandbox execution could not be exercised.
> Read [docs/IMPLEMENTATION_STATUS.md](docs/IMPLEMENTATION_STATUS.md) and [docs/REPAIR_AUDIT.md](docs/REPAIR_AUDIT.md) before relying on it.

## Start (one command)

Requires Docker with Compose v2, the gVisor `runsc` runtime configured on the Docker host, and internet access for the first build.

```bash
docker compose up --build
```

| What | URL |
|---|---|
| Application | http://localhost:3000 |
| API | http://localhost:8000 |
| API docs | http://localhost:8000/docs |

- Stop: `docker compose down` (add `-v` to **delete all data**).
- Logs: `docker compose logs -f backend` (or `frontend`, `postgres`, `migrate`).
- Production-style frontend build: `docker compose -f docker-compose.yml -f docker-compose.prod.yml up --build`
- Source is copied into the images (no hot reload): rerun the command after editing.

**Groq is the default provider.** Copy `.env.example` to `.env`, create a Groq API key, and set the three model
IDs to models enabled for your account. Groq's current catalog lists `openai/gpt-oss-120b` as a production
candidate, but verify account access through Groq's Models API before using it. For an existing `.env`, change only
`LLM_PROVIDER`, `LLM_BASE_URL`, `LLM_API_KEY`, and the three model entries; preserve database settings and passwords.
The previous OpenAI key is not interchangeable with a Groq key. `LLM_PROVIDER=mock` is an explicit development/test
option and the UI identifies its fixed sample output.

To verify account-enabled models, use Groq's authenticated `GET https://api.groq.com/openai/v1/models` endpoint
with your Groq API key and use an exact returned `id`; see Groq's [supported models catalog](https://console.groq.com/docs/models).
The application validates a model when it makes a request; there is no fallback to another model or provider.
If Groq returns 403, check organization and project model permissions in Groq Console; 404 means the configured
model ID is not available at that endpoint.

**Voice** downloads the Faster-Whisper model on first use (needs internet; cached in a volume).

**Database configuration:** Compose builds both URLs with the `postgres` service hostname. The application role
uses `POSTGRES_USER`/`POSTGRES_PASSWORD`; the metadata reader uses `metadata_reader`/`METADATA_PASSWORD`. The
metadata URL can be overridden with `METADATA_DATABASE_URL`. Set `APPROVED_SCHEMAS` (and optionally
`APPROVED_TABLES`). The reader needs schema `USAGE` and no table `SELECT` grants. Discovery reads metadata only.

The demo schema and metadata role are initialized only when PostgreSQL creates a new data volume. Changing
`POSTGRES_PASSWORD` or `METADATA_PASSWORD` in `.env` does **not** update roles in an existing volume. Keep the
existing data: connect as that volume's existing database superuser and use psql's password prompt to update the
roles to match `.env`:

```text
docker compose exec -it postgres psql -U <existing-superuser> -d <database>
\password <POSTGRES_USER>
\password metadata_reader
```

Enter the matching `.env` password at each hidden prompt. `POSTGRES_USER` in a changed `.env` does not rename the
existing role; use the existing volume's actual superuser to connect. Use URL-safe passwords (letters, digits,
hyphen, underscore) with the Compose-built connection URLs. SQL generation and validation use the PostgreSQL dialect.

## Scope
- Included: single-user chat history, follow-ups, text and voice input, SQL and Python workflows, governance, audit log,
  editable code, isolated Python execution, and read-only SQL execution on a synthetic database.
- Excluded by design: login, registration, JWT, RBAC, and user tables.
- Because there is no authentication, ports bind to `127.0.0.1` and the API checks the Host header.
  **Do not expose it to a network.**

## Stack
Next.js (App Router), React, TypeScript, Tailwind, TanStack Query, Zustand, Zod, Monaco · FastAPI, Pydantic,
SQLAlchemy 2, Alembic, psycopg 3 · LangGraph, LangChain · PostgreSQL 16 · SQLGlot, Python `ast`, Ruff ·
Faster-Whisper · Docker Compose. Versions are compatible **ranges**; there are no lock files yet.

## Architecture
```text
Browser (Next.js) --HTTP--> FastAPI: host check, CORS, size and rate limits, schemas
                              |
                          ChatService: idempotency claim, redaction
                              |
                          LangGraph Super Agent
   input_validation > guardrails > governance > load_context > super_agent > output_routing
        SQL:    schema_retrieval > sql_generation > sql_validation
        Python: python_generation > python_validation
   > output_governance (> retry_handling > same branch) > finalize > persistence
                              |
                 PostgreSQL: app tables + LangGraph checkpoint tables
Voice: audio > /voice/transcribe > visible transcript > the same /chat pipeline
```

| Worker | Responsibility |
|---|---|
| Super Agent (planner) | Groq intent planning, explicit output-type enforcement, clarification, contextual follow-ups |
| Schema worker | Metadata-only reflection and relevance ranking |
| SQL / Python generators | Structured model output through the model adapter |
| SQL validator | SQLGlot AST, read-only, table/column/function policy |
| Python validator | AST import and API policy, plus Ruff |
| Conversation manager | History, bounded context, concurrency, idempotency |
| Governance | Input screen, secret/ID blocking, output gate, audit |
| Voice service | Content-based format check, transcription |

## Layout
```text
backend/app/   api, agents, core, database, governance, graph, memory, security, services, voice, workers
backend/       migrations, tests, Dockerfile
frontend/      src/{app,components,hooks,services,store,types,lib}, tests, e2e
db/init/       demo schema and metadata-only role
scripts/       verify_database.sh, verify_environment.py
docs/          architecture, workflow, api, security, status, decisions
```

## Database
`conversations` (with a server-owned `thread_id`), `messages` (a constraint allows stored code only when approved),
`audit_logs`, `chat_requests` (idempotency, one active request per conversation). LangGraph creates and owns its
checkpoint tables. Details: [docs/architecture.md](docs/architecture.md). Endpoints: [docs/api.md](docs/api.md).

## Tests
```bash
cd backend && pip install -r requirements-dev.txt && ruff check . && pytest
cd frontend && npm install && npm run lint && npm run typecheck && npm run test && npm run build
cd frontend && npx playwright install chromium && npm run e2e     # stack running, LLM_PROVIDER=mock
sh scripts/verify_database.sh                                     # local PostgreSQL 16 binaries, non-root
```
`.github/workflows/ci.yml` runs all of these except `verify_database.sh`, including the stack integration tests.
It has not been run yet.

## Security and limitations
See [docs/security.md](docs/security.md). In short: static validation does not prove code is safe or correct.
Review all output before running it anywhere.
# Integrated code editor and runners

Generated Python and SQL snippets can be edited in Monaco, run, reset, saved, downloaded, or sent through the existing Super Agent for an AI edit. Python runs in a separate container configured with Docker's `runsc` (gVisor) runtime, a read-only root filesystem, per-run UID, resource limits, and bounded input/output. The runner is reachable only on an internal backend/runner network, requires a shared token, and installs a per-process seccomp filter that denies network syscalls before user code starts. **Do not remove `runtime: runsc` or publish the runner port.** If the host has no `runsc` runtime, Compose fails to start the runner rather than running code in the API process.

Before starting the stack, install gVisor for Docker on the host. On Debian or Ubuntu, the official package setup is:

```bash
sudo apt-get update
sudo apt-get install -y apt-transport-https ca-certificates curl gnupg
curl -fsSL https://gvisor.dev/archive.key | sudo gpg --dearmor -o /usr/share/keyrings/gvisor-archive-keyring.gpg
echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/gvisor-archive-keyring.gpg] https://storage.googleapis.com/gvisor/releases release main" | sudo tee /etc/apt/sources.list.d/gvisor.list >/dev/null
sudo apt-get update
sudo apt-get install -y runsc
sudo runsc install
sudo systemctl restart docker
```

Confirm `sudo docker info --format '{{json .Runtimes}}'` lists `runsc`, test it with `sudo docker run --rm --runtime=runsc hello-world`, then run `sudo ./scripts/check_gvisor.sh`. Set `PYTHON_RUNNER_TOKEN` to a random value of at least 32 characters (for example, `openssl rand -hex 32`) in `.env`; it is shared only by backend and runner. See the [gVisor installation guide](https://gvisor.dev/docs/user_guide/install/) and [Docker quick start](https://gvisor.dev/docs/user_guide/quick_start/docker/). Set the three `SQL_TEST_*` values in `.env`; the test database contains only reproducible synthetic records and is reachable only on its private Compose network. Its reader credentials are separate from `DATABASE_URL`, and backend configuration rejects any SQL test URL whose database name is not `codeagent_test`.

After configuring the host runtime, start with `docker compose up --build`. Existing databases should run the normal migration step to revision `0002`; the SQL test database initializes independently on its first start. SQL execution allows one validated SELECT and runs under a read-only database role and transaction with a 3-second timeout, 200-row cap, and bounded result payload.

