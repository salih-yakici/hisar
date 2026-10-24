"""Sandbox uçlarının bağımlılıkları: oturum servisi ve servis belirteci sürecin bileşiminden (`app.state`); yalnızca
agent-service ve runs-worker çağırır (sandbox ağı, servis belirteci; ADR-042)."""
from fastapi import Request

from hisar_core.service_token import require_service_token
from modules.sandbox.ports import McpRelay
from modules.sandbox.services.agent_sessions import AgentSandboxSessions

Sessions = AgentSandboxSessions


async def require_service(request: Request) -> None:
    await require_service_token(lambda: request.app.state.service_token)(request)


def get_sessions(request: Request) -> Sessions:
    return request.app.state.sessions


def get_relay(request: Request) -> McpRelay:
    return request.app.state.relay
