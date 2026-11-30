import uuid

from fastapi import APIRouter, Query, Request, Response

from app.api.v1.schemas import ConversationCreate, ConversationOut, ConversationUpdate, MessageOut

router = APIRouter(prefix="/conversations", tags=["conversations"])


@router.post("", response_model=ConversationOut, status_code=201)
async def create(body: ConversationCreate, request: Request):
    return await request.app.state.repo.create(body.title)


@router.get("", response_model=list[ConversationOut])
async def list_conversations(request: Request, limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0)):
    return await request.app.state.repo.list_conversations(limit, offset)


@router.get("/{conversation_id}", response_model=ConversationOut)
async def get_conversation(conversation_id: uuid.UUID, request: Request):
    return await request.app.state.repo.get(str(conversation_id))


@router.get("/{conversation_id}/messages", response_model=list[MessageOut])
async def get_messages(conversation_id: uuid.UUID, request: Request):
    return await request.app.state.repo.messages(str(conversation_id))


@router.patch("/{conversation_id}", response_model=ConversationOut)
async def rename(conversation_id: uuid.UUID, body: ConversationUpdate, request: Request):
    return await request.app.state.repo.rename(str(conversation_id), body.title)


@router.delete("/{conversation_id}", status_code=204)
async def delete_conversation(conversation_id: uuid.UUID, request: Request):
    await request.app.state.chat.delete_conversation(str(conversation_id))
    return Response(status_code=204)
