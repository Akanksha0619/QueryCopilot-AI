from fastapi import APIRouter, Request

router = APIRouter(tags=["agents"])


@router.get("/agents")
async def agents(request: Request):
    settings = request.app.state.settings
    return [{"name": "Super Agent", "output_types": ["sql", "python"], "inputs": ["text", "voice"],
             "executes_code": False, "provider": settings.llm_provider,
             "is_mock": settings.llm_provider == "mock"}]
