# Decisions
1. **Explicit output routing.** The selected type is authoritative and no model may guess a missing type. Greeting handling is deterministic; semantic Super Agent planning remains incomplete and `SUPER_AGENT_MODEL` is not yet used.
2. **Groq's official async SDK plus a mock.** One shared client handles Super Agent planning and both code generators; model IDs remain independently configurable.
3. **psycopg 3 instead of asyncpg.** LangGraph's PostgreSQL saver uses psycopg, so there is one driver.
4. **Python import allowlist, not a denylist.** No filesystem or network libraries are approved.
5. **Voice returns a transcript first**, so the user can correct it and choose the output type.
6. **Lexical schema retrieval; pgvector and BGE deferred.** Therefore the plain PostgreSQL image is used.
   This is a departure from the specification.
7. **No Redis or streaming.** One backend process needs neither.
8. **Hand-written shadcn-style primitives** (the shadcn CLI could not run). Native `<dialog>` for modals.
9. **Zod without React Hook Form**: each form has one field.
10. **Monaco is served locally**, not from its default CDN.
11. **Raw-SQL migration**, so the same SQL can be checked with `psql`.
12. **No lock files were fabricated.** Generate them from a real install and commit them.
13. **Model benchmarking not done.** Qwen2.5-7B-Instruct, Qwen2.5-Coder and XiYanSQL remain candidates.
14. **Groq token limit.** Send `max_completion_tokens` directly to Groq Chat Completions; omit optional sampling and response-format parameters for wider model compatibility. Never retry unsupported payloads with deprecated `max_tokens` automatically.
15. **Groq model IDs stay environment-configured.** The public catalog includes `openai/gpt-oss-120b`, but account access must be confirmed with the authenticated models endpoint; no account access or ID is assumed.
