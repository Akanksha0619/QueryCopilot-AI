# Implementation status (2026-11-30)

## Runner transport repair (latest work)

- Confirmed from the supplied diagnostics: backend has the correct supplementary GID but its mounted volume contains
  no runner socket inode; Compose had already declared `PYTHON_RUNNER_URL` while backend settings/client still used a
  Unix socket. The runner was therefore unreachable through the configured client.
- Replaced UDS with authenticated HTTP on port 8765. Backend and runner share only a dedicated internal Compose
  network; the port is not published. Removed the socket volume and stale socket settings.
- Added a minimum-length shared token, bounded concurrent HTTP handling, strict response validation, readiness probe,
  and a seccomp filter in the trusted launcher that blocks socket/io_uring syscalls before user code executes.
  The token is not passed into the execution process.
- Added loopback protocol/auth and seccomp smoke tests. `python3 backend/tests/unit/test_runner_transport.py` passed
  (3 tests) when run with the needed loopback permission; it uses a stub executor and never executes submitted source.
- `python3 -m compileall` and `docker compose config --quiet` pass after the changes.
- Docker daemon access is denied in this coding environment even for the requested escalation. Thus the Compose
  rebuild, actual `runsc` runtime inspection, backend-to-runner health request, and real execution cases still need
  to be run on the host. CI now installs/registers gVisor and attaches its integration test container to the runner
  network so the existing ready check can exercise that dependency.

## Integrated editor and runners (latest work)

- Implemented editable Monaco with Python/SQL-specific run actions, Python sample stdin, output/result panels, AI Edit
  through the governed Super Agent graph, reset, save, copy, and download. User-edited and AI-edited code are stored
  separately from immutable generated code (migration `0002`).
- Added a Python runner service accessed over authenticated private HTTP. Compose configures its container for gVisor
  `runsc`, read-only root, per-run UID, CPU/memory/process/runtime limits, and bounded input/output. User processes
  receive a no-network seccomp filter. No API-side execution fallback exists.
- Added a separate synthetic PostgreSQL service and SQL executor. Configuration requires the `sql-test-db` host and
  `codeagent_test` database; the executor validates against a fixed catalog and uses a read-only transaction, timeout,
  and bounded rows/results.
- Added API routes under `/api/v1/execution`: `POST /python`, `POST /sql`, `POST /ai-edit`, and
  `PATCH /conversations/{conversation_id}/messages/{message_id}/code`.
- **Verified here:** frontend typecheck, lint (pre-existing warning only), Vitest (8 tests), production build,
  Python syntax compilation, and `docker compose config --quiet` pass.
- **Not verified here:** backend pytest/import/runtime, Alembic/PostgreSQL migration, real SQL query execution, Python
  execution inside gVisor, container image build, or full Compose startup. Backend packages are absent in the local
  Python environment; Docker daemon access is denied from this coding environment. The target host reports `runsc`,
  but this agent could not inspect or launch its daemon.

Current repair shell: Python 3.12.3 and Node 22. Pytest, Ruff, Vitest and TypeScript are not installed. Docker Compose CLI is available, but Docker API access is denied.

## Executed
| Check | Result |
|---|---|
| `docker compose config -q` | passed; validates configuration only, does not build or start services |
| `python3 -m compileall -q backend/app backend/tests` | passed; syntax compilation only, not imports or runtime verification |
| `python -m pytest -q` | not run: `python` command is unavailable |
| `python3 -m pytest -q` | blocked: pytest is not installed (`No module named pytest`) |
| `ruff check .` | blocked: Ruff is not installed |
| `npm test -- --run` | blocked: frontend dependencies/Vitest are not installed |
| `npm run typecheck` | blocked: frontend dependencies/TypeScript are not installed |

The 2026-11-26 pytest/Ruff/database/frontend-transpile results below are historical and do not verify this repair pass.

## Not executed (unverified)
FastAPI app and endpoints · LangGraph compile and run · PostgreSQL checkpointer · Alembic · SQLAlchemy repository ·
schema inspector · **SQLGlot validator** · LangChain adapter and any real model · Faster-Whisper ·
`npm install`, lint, full typecheck, Vitest, build · Playwright · CI workflow · image builds ·
**`docker compose up --build`** · UI appearance, responsiveness and accessibility · dependency version compatibility.

## Changes made during this repair pass

- Added `docs/REPAIR_AUDIT.md` with findings, root causes, affected files, corrections, and verification methods.
- Replaced the OpenAI-compatible generation adapter with a single shared Groq async SDK client. Groq is now the settings and Compose default; missing API key/model returns safe errors, with no provider fallback.
- Connected the Super Agent's typed intent/conversation/follow-up plan to the configured Groq Super Agent model. SQL/Python generation still use separate configured Groq model IDs and workflows; explicit output selection is enforced.
- Added a simple greeting/thanks path which persists a conversational response without asking for SQL/Python or starting either code workflow; added a workflow test.
- Updated Compose, `.env.example`, README, API response status and frontend status types.
- Requests use Groq's `max_completion_tokens`; optional `temperature`, `top_p`, tool calling, and response-format fields are omitted. Provider failures map to safe actionable messages for authentication, unsupported model/parameters, throttling, timeout, and connection errors.
- Schema failures now distinguish common authentication, DNS, connection, and schema-permission errors without returning connection strings or credentials.
- Voice transcription now submits the displayed transcript through the common chat path automatically, preserving the selected output; clarification keeps the draft available for correction/resubmission.
- `.env` presence was checked without printing values: provider endpoint/key, model variables, and both database passwords are set; metadata URL uses Compose's generated URL. A read-only authenticated Groq models-list request returned HTTP 403, so account/project permissions or model-list access need review. The response body and key were not printed.
- Replaced the `langchain-openai` dependency with the official Groq Python SDK and added tests for Groq request kwargs, Super Agent model use, and safe error mapping. They could not run because pytest is unavailable.
- Preserved the existing `.env` and database passwords. It still needs the Groq endpoint, Groq key, provider name, and Groq-enabled model IDs described in README before the migrated backend can start requests.
- Official Groq catalog was checked. `openai/gpt-oss-120b` is listed as a production candidate with JSON mode, reasoning, and coding capabilities; account-specific model availability was not tested because a Groq API key was not verified.

## Current verification limitations

`docker compose config -q` and `python3 -m compileall -q backend/app backend/tests` passed. Pytest, Ruff, Vitest and TypeScript are absent. `docker compose ps -a` was attempted and failed because access to `/var/run/docker.sock` is denied, including on the escalated retry. Groq's read-only models endpoint returned HTTP 403; no chat completion was attempted. No dependencies were installed. Whisper, PostgreSQL integration, LangGraph runtime, Docker image builds, and browser workflows remain unverified. This repair pass does not fulfill every requested acceptance criterion.

## Defects found and fixed during the earlier build
- Python validator bypass through standard-library re-exports (`enum.bltns.eval`).
- Persistence errors were swallowed by the node error wrapper.
- Request IDs could exceed the audit column length.
- Repository method `list` broke later annotations (import crash).
- Two graph node names matched state keys, which LangGraph rejects.

The last two were in code that tests could not import. Expect that more issues may appear on the first real run.

## Phases
All twelve have code except as listed below. **None meets its full quality gate**, because dependencies were unavailable.

## Not implemented or partial
- pgvector extension, schema metadata/embedding tables, BGE retrieval, `scripts/index_schema.py`.
- Model benchmarking and real-model quality evaluations.
- Lock files.
- shadcn/ui CLI components; React Hook Form; skeleton loaders.
- Frontend tests are partial (4 tests): no coverage yet for app rendering, sidebar, new chat, history list,
  code viewer, copy, download, voice, loading/error states or responsive layout.
- Schema inspection still lacks focused coverage. Model adapter tests were added in this pass but remain unexecuted. Voice has validation tests only; automatic transcript submission lacks a frontend test.
- Playwright voice test stubs transcription; there is no real speech fixture. One-command startup is exercised only by CI.
- Conversation list shows the latest 200, without paging. No summarizer. No hot reload in Compose.

## Acceptance scenarios
| Scenario | State |
|---|---|
| A SQL | Routing tested with a stub validator; full path unverified |
| B Python | Node path with real AST and Ruff passes (mock model); API and UI unverified |
| C Ambiguous | Node path passes |
| D Voice | Unverified |
| E Follow-up | Planner and context logic pass; end to end unverified |
| F Security | Screening and blocking pass; audit row in the real app unverified |
| G Retry | Passes at node level |
| H Frontend | Unverified |
| I One command | Compose file valid; startup unverified |

## Next actions
1. Run `docker compose up --build`; fix any build or startup errors.
2. Run `pip install -r requirements-dev.txt && pytest` and make the SQLGlot tests pass before trusting SQL approval.
3. Run the integration tests, frontend gates and Playwright (see CI workflow).
4. Commit lock files.
5. Configure a real model and a Whisper run; evaluate quality.
6. Implement the missing items above.
