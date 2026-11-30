# Workflows

**Text.** `POST /chat` claims the conversation, redacts secrets, and runs the graph with a fresh per-turn state.

**Super Agent.** Simple greetings are answered without a model call or code routing. Other turns are planned by the
configured Groq Super Agent model using bounded conversation context. The planner returns a typed intent, possible
output type, follow-up flag, and conversational reply. A deterministic guard enforces the business rule: an explicit
selector wins unless the message explicitly conflicts; without a selector, SQL/Python must be explicit in the request
or inherited from a model-identified unambiguous follow-up. Ambiguous code requests are clarified and start no worker.

**SQL.** Metadata is re-read on every turn (so revoked tables are not reused) and ranked lexically with foreign-key
expansion. Then generate, validate, output gate. If no table matches in a large catalog, the user is asked.

**Python.** Generate, AST policy, Ruff, output gate. No schema access.

**Retry.** A failed validation sends the error list back to the same generator, up to `MAX_AGENT_RETRIES` (default 2).
After that the status is `failed`, and rejected code is neither returned nor saved as message code.
Model transport retries are separate (`llm_transport_retries`, default 1).

**Voice.** Audio is size- and content-checked, transcribed in memory, and returned as text. The user reviews it, picks
the output type, and sends it through the same `/chat` pipeline with `input_mode: voice`.

**History.** The model sees at most 6 recent messages (about 6,000 characters) plus the previous approved code on a
follow-up. Blocked and errored turns are excluded. There is no summarizer.

**Errors.** Provider, schema and workflow errors produce `status: error` with a safe message. The idempotency claim is
released so a retry really reruns; the failed attempt stays visible in history.
