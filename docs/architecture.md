# Architecture

## Layers
| Layer | Location | Responsibility |
|---|---|---|
| Presentation | `frontend/` | Display and input only; no business rules |
| Gateway | `app/api/` | Request ID, size and rate limits, schemas, error envelope |
| Orchestration | `app/graph/`, `app/agents/` | State, topology, nodes, planner, prompts |
| Workers | `app/workers/` | Schema, SQL, Python |
| Governance | `app/security/`, `app/governance/` | Screening, redaction, output gate, audit |
| Persistence | `app/database/`, `app/memory/` | Repository, bounded context |
| Adapters | `app/services/`, `app/voice/` | Model providers, transcription |

Security, governance, validators, nodes and routing do not import web, ORM or graph libraries.
`routing.py` holds the topology as data; `workflow.py` compiles it into LangGraph.
Dependencies (model, context loader, schema loader, persistence) are injected.

The browser calls the API directly at the host-published port. Containers reach PostgreSQL as `postgres:5432`.
The database network is internal and PostgreSQL publishes no host port.

## Data
- `messages.seq` gives stable ordering. Deleting a conversation cascades to messages and request claims.
  Audit rows stay, with the conversation link cleared.
- Messages, the idempotency result and the audit row commit in one transaction.
- `chat_requests` has a partial unique index: one active request per conversation. Stale claims expire after
  `REQUEST_STALE_SECONDS`.
- Checkpoints are separate. `AsyncPostgresSaver.setup()` runs in the `migrate` job; deleting a conversation calls
  `adelete_thread`. That cleanup is not atomic with the row deletion.
- The migration SQL is the schema authority; the ORM models mirror it, so do not rely on Alembic autogenerate.

## Version 2 path
Add an owner column and ownership filtering in the repository, plus authentication at the gateway. Workers and graph
nodes do not need user knowledge. This is a design intention, not something tested.
