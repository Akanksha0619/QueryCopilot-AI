import hashlib
import json
import logging
from dataclasses import replace

from app.core.config import Settings
from app.core.exceptions import AppError
from app.governance.audit import build_event
from app.graph.nodes import Dependencies
from app.graph.state import new_state
from app.graph.workflow import build_graph
from app.memory.context import MAX_MESSAGES, build_context
from app.security.pii_detection import BLOCKING, detect, redact

from .turns import build_turn

log = logging.getLogger("chat")


class ChatService:
    def __init__(self, settings: Settings, repository, llm, schema_worker, checkpointer):
        self.settings, self.repo, self.llm, self.checkpointer = settings, repository, llm, checkpointer
        # Keyed by conversation id: the database allows only one active request per conversation.
        self._responses: dict[str, dict] = {}
        self._keys: dict[str, str] = {}
        deps = Dependencies(llm=llm, load_context=self._context, load_catalog=schema_worker.load,
                            persist=self._persist, max_input_chars=settings.max_input_chars)
        self.graph = build_graph(deps, settings.max_agent_retries, checkpointer)
        # Code edit requests include a bounded source file and still traverse the same guardrails,
        # validators, output governance, checkpoint, and persistence callbacks.
        self.edit_graph = build_graph(replace(deps, max_input_chars=60_000), settings.max_agent_retries, checkpointer)

    async def _context(self, conversation_id: str) -> dict:
        # Fetch extra rows so excluded turns do not crowd out usable context.
        return build_context(await self.repo.messages(conversation_id, last=MAX_MESSAGES * 3))

    async def _persist(self, state: dict) -> None:
        user, assistant, response = build_turn(state)
        output = state.get("output_type")
        audit = build_event(state, self.llm.model_id(output) if output else None)
        await self.repo.save_turn(self._keys[state["conversation_id"]], state["conversation_id"],
                                  user, assistant, response, audit)
        self._responses[state["conversation_id"]] = response

    async def handle(self, *, request_id: str, idempotency_key: str, conversation_id: str, message: str,
                     requested_output: str | None, input_mode: str, edit: bool = False) -> dict:
        digest = hashlib.sha256(json.dumps([message, requested_output, input_mode]).encode()).hexdigest()
        cached = await self.repo.begin_request(idempotency_key, conversation_id, digest,
                                               self.settings.request_stale_seconds)
        if cached:
            return cached
        self._keys[conversation_id] = idempotency_key
        try:
            thread = await self.repo.thread_id(conversation_id)
            # Redact before the graph so secrets never reach a checkpoint, prompt or table.
            state = new_state(request_id=request_id, conversation_id=conversation_id, thread_id=thread,
                              user_input=redact(message, BLOCKING), requested_output=requested_output,
                              sensitive_kinds=sorted(detect(message)), input_mode=input_mode)
            graph = self.edit_graph if edit else self.graph
            await graph.ainvoke(state, {"configurable": {"thread_id": thread}, "recursion_limit": 60})
            return self._responses.pop(conversation_id)
        except AppError:
            raise
        except Exception as exc:
            log.error("workflow failed", exc_info=True)
            raise AppError("The request could not be completed.") from exc
        finally:
            self._keys.pop(conversation_id, None)
            self._responses.pop(conversation_id, None)
            await self.repo.release_request(idempotency_key)  # no-op once completed

    async def delete_conversation(self, conversation_id: str) -> None:
        thread = await self.repo.delete(conversation_id)
        await self.checkpointer.adelete_thread(thread)
