import uuid
from datetime import timedelta

from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.exceptions import Conflict, NotFound

from .models import AuditLog, ChatRequest, Conversation, Message

DEFAULT_TITLE = "New chat"


def conversation_dict(c: Conversation) -> dict:
    return {"id": str(c.id), "title": c.title, "status": c.status, "created_at": c.created_at, "updated_at": c.updated_at}


def message_dict(m: Message) -> dict:
    return {"id": str(m.id), "role": m.role, "content": m.content, "requested_output": m.requested_output,
            "generated_code": m.generated_code, "validation_status": m.validation_status,
            "edited_code": m.edited_code, "ai_edited_code": m.ai_edited_code,
            "metadata": m.meta, "created_at": m.created_at}


class Repository:
    def __init__(self, sessions: async_sessionmaker[AsyncSession]):
        self.sessions = sessions

    async def _get(self, session: AsyncSession, conversation_id: str) -> Conversation:
        found = await session.get(Conversation, uuid.UUID(str(conversation_id)))
        if found is None:
            raise NotFound("Conversation not found.")
        return found

    async def create(self, title: str | None = None) -> dict:
        async with self.sessions.begin() as session:
            row = Conversation(title=title or DEFAULT_TITLE)
            session.add(row)
            await session.flush()
            await session.refresh(row)
            return conversation_dict(row)

    async def list_conversations(self, limit: int, offset: int) -> list[dict]:
        async with self.sessions() as session:
            rows = await session.scalars(select(Conversation).order_by(Conversation.updated_at.desc(), Conversation.id)
                                         .limit(limit).offset(offset))
            return [conversation_dict(r) for r in rows]

    async def get(self, conversation_id: str) -> dict:
        async with self.sessions() as session:
            return conversation_dict(await self._get(session, conversation_id))

    async def thread_id(self, conversation_id: str) -> str:
        async with self.sessions() as session:
            return str((await self._get(session, conversation_id)).thread_id)

    async def rename(self, conversation_id: str, title: str) -> dict:
        async with self.sessions.begin() as session:
            row = await self._get(session, conversation_id)
            row.title, row.updated_at = title, func.now()
            await session.flush()
            await session.refresh(row)
            return conversation_dict(row)

    async def delete(self, conversation_id: str) -> str:
        async with self.sessions.begin() as session:
            row = await self._get(session, conversation_id)
            thread = str(row.thread_id)
            await session.delete(row)  # database cascades messages and requests
            return thread

    async def messages(self, conversation_id: str, last: int | None = None) -> list[dict]:
        async with self.sessions() as session:
            await self._get(session, conversation_id)
            query = select(Message).where(Message.conversation_id == uuid.UUID(str(conversation_id)))
            query = query.order_by(Message.seq.desc())
            if last:
                query = query.limit(last)
            return [message_dict(m) for m in reversed(list(await session.scalars(query)))]

    async def save_edited_code(self, conversation_id: str, message_id: str, code: str) -> dict:
        async with self.sessions.begin() as session:
            row = await session.scalar(select(Message).where(
                Message.id == uuid.UUID(str(message_id)),
                Message.conversation_id == uuid.UUID(str(conversation_id)),
                Message.role == "assistant", Message.generated_code.is_not(None)))
            if row is None:
                raise NotFound("Generated code message not found.")
            row.edited_code = code
            row.ai_edited_code = None
            return {"message_id": str(row.id), "edited_code": code}

    async def save_ai_edited_code(self, conversation_id: str, message_id: str, code: str) -> None:
        async with self.sessions.begin() as session:
            row = await session.scalar(select(Message).where(
                Message.id == uuid.UUID(str(message_id)),
                Message.conversation_id == uuid.UUID(str(conversation_id)),
                Message.role == "assistant", Message.generated_code.is_not(None)))
            if row is None:
                raise NotFound("Generated code message not found.")
            row.ai_edited_code = code

    async def begin_request(self, key: str, conversation_id: str, payload_hash: str, stale_seconds: int) -> dict | None:
        """Claims the conversation. Returns the stored response for a completed duplicate."""
        try:
            async with self.sessions.begin() as session:
                await self._get(session, conversation_id)
                cid = uuid.UUID(str(conversation_id))
                await session.execute(delete(ChatRequest).where(
                    ChatRequest.conversation_id == cid, ChatRequest.status == "in_progress",
                    ChatRequest.created_at < func.now() - timedelta(seconds=stale_seconds)))
                existing = await session.get(ChatRequest, key)
                if existing:
                    if existing.payload_hash != payload_hash or existing.conversation_id != cid:
                        raise Conflict("This idempotency key was already used for a different request.")
                    if existing.status == "completed":
                        return existing.response
                    raise Conflict("This request is still being processed.")
                session.add(ChatRequest(idempotency_key=key, conversation_id=cid,
                                        payload_hash=payload_hash, status="in_progress"))
        except IntegrityError as exc:
            raise Conflict("Another request is already running in this conversation.") from exc
        return None

    async def release_request(self, key: str) -> None:
        async with self.sessions.begin() as session:
            await session.execute(delete(ChatRequest).where(ChatRequest.idempotency_key == key,
                                                            ChatRequest.status == "in_progress"))

    async def save_turn(self, key: str, conversation_id: str, user: dict, assistant: dict,
                        response: dict, audit: dict) -> None:
        """Messages, idempotency result and audit event commit atomically."""
        cid = uuid.UUID(str(conversation_id))
        async with self.sessions.begin() as session:
            conversation = await self._get(session, conversation_id)
            claim = (ChatRequest.idempotency_key == key, ChatRequest.status == "in_progress")
            if response["status"] == "error":
                result = await session.execute(delete(ChatRequest).where(*claim))  # allow a real retry
            else:
                result = await session.execute(update(ChatRequest).where(*claim).values(status="completed", response=response))
            if result.rowcount != 1:
                raise Conflict("This request was superseded. Send it again.")
            session.add(Message(conversation_id=cid, role="user", **user))
            await session.flush()  # guarantees user.seq < assistant.seq
            session.add(Message(conversation_id=cid, role="assistant", **assistant))
            if conversation.title == DEFAULT_TITLE and response["status"] != "blocked":
                conversation.title = user["content"][:60]
            conversation.updated_at = func.now()
            session.add(AuditLog(conversation_id=cid, event_type=audit["event_type"],
                                 policy_decision=audit["policy_decision"], meta=audit["metadata"],
                                 request_id=audit["request_id"]))

    async def audit(self, event_type: str, decision: str, request_id: str, metadata: dict) -> None:
        async with self.sessions.begin() as session:
            session.add(AuditLog(event_type=event_type, policy_decision=decision, request_id=request_id, meta=metadata))
