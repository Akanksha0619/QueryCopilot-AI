# API (interactive docs at `/docs`)

Errors: `{"error": {"code": "...", "message": "...", "request_id": "..."}}`

| Method | Path | Success |
|---|---|---|
| GET | `/health`, `/health/ready` | 200 (503 if not ready) |
| GET | `/api/v1/agents` | 200 |
| POST | `/api/v1/chat` | 200 |
| POST | `/api/v1/voice/transcribe` (multipart `file`) | 200 `{"text": "..."}` |
| POST / GET | `/api/v1/conversations` (`limit`, `offset`) | 201 / 200 |
| GET / PATCH / DELETE | `/api/v1/conversations/{id}` | 200 / 200 / 204 |
| GET | `/api/v1/conversations/{id}/messages` | 200 |

Create body: `{}` or `{"title": "..."}`. Rename body: `{"title": "..."}`.

## Chat
```json
{"conversation_id": "<uuid>", "message": "find employees earning more than 50000",
 "requested_output": "sql", "input_mode": "text", "idempotency_key": "<uuid>"}
```
Illustrative response (not captured from a running server):
```json
{"conversation_id": "…", "request_id": "…", "user_message_id": "…", "assistant_message_id": "…",
 "status": "approved", "output_type": "sql", "message": "…", "code": "SELECT …", "retry_count": 0,
 "validation": {"passed": true, "errors": [], "warnings": [], "checks": ["…"], "note": "…"},
 "policy_reasons": [], "error_code": null}
```
`status`: `approved`, `failed`, `blocked`, `clarification`, `error`. Governance outcomes and model errors during the
workflow are HTTP 200 with a status; check `status`, not only the HTTP code. `code` is set only when approved.
`requested_output` may be omitted. Reusing a key with the same payload returns the stored result; a different payload,
or a second concurrent request in the conversation, returns 409.

Other codes: 404 unknown conversation, 413 too large, 422 invalid input or audio, 429 rate limited,
503 speech model unavailable.
