from fastapi import APIRouter, Request

from app.api.v1.schemas import ChatIn, ChatOut

router = APIRouter(tags=["chat"])


@router.post("/chat", response_model=ChatOut)
async def chat(body: ChatIn, request: Request):
    return await request.app.state.chat.handle(
        request_id=request.state.request_id, idempotency_key=body.idempotency_key,
        conversation_id=str(body.conversation_id), message=body.message,
        requested_output=body.requested_output, input_mode=body.input_mode)
