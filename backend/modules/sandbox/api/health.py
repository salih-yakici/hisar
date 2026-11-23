from typing import Any

from fastapi import APIRouter, Request

router = APIRouter()


@router.get("/health")
async def health(request: Request) -> dict[str, Any]:
    """`isolation`: gvisor (sunucu) | runc-dev (yalnızca yerel geliştirme; yalıtım zayıf)."""
    runtime = request.app.state.sessions.runtime
    return {"status": "ok", "isolation": "gvisor" if runtime == "runsc" else "runc-dev"}
