"""Sandbox uçlarının bağımlılıkları: oturum servisi ve servis belirteci sürecin bileşiminden (`app.state`); yalnızca
agent-service ve runs-worker çağırır (sandbox ağı, çağıran başına servis belirteci; ADR-042, SG F1.4)."""
from uuid import UUID

from fastapi import Request

from hisar_core import tenant_assertion
from hisar_core.errors import AppError
from hisar_core.service_token import require_service_token
from modules.sandbox.ports import McpRelay
from modules.sandbox.services.agent_sessions import AgentSandboxSessions

Sessions = AgentSandboxSessions


async def require_service(request: Request) -> None:
    await require_service_token(lambda: request.app.state.service_tokens)(request)


AUDIENCE = "sandbox-service"


async def get_tenant(request: Request) -> UUID:
    """Kurum, çağıranın imzalı bildiriminden (SG F0.2); gövdedeki ya da sorgudaki `tenant_id` yalnızca eşleşme
    denetimine girer."""
    tenant = tenant_assertion.verify(request.app.state.tenant_key,
                                     request.headers.get(tenant_assertion.TENANT_ASSERTION_HEADER, ""), AUDIENCE)
    if tenant is None:
        raise AppError("not_authenticated", 401, "Kurum bildirimi geçersiz")
    return tenant


def same_tenant(given: UUID | None, tenant: UUID) -> None:
    """Eski çağıranlar `tenant_id` gönderir: bildirimle çelişirse kaynak yokmuş gibi (404, varlık sızmaz)."""
    if given is not None and given != tenant:
        raise AppError("sandbox_session_not_found", 404, "Oturum bulunamadı")


def get_sessions(request: Request) -> Sessions:
    return request.app.state.sessions


def get_relay(request: Request) -> McpRelay:
    return request.app.state.relay
