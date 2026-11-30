from fastapi import APIRouter

from .endpoints import agents, chat, conversations, execution, voice

api_router = APIRouter(prefix="/api/v1")
for module in (agents, chat, conversations, execution, voice):
    api_router.include_router(module.router)
