from agent_service.domain.caller import CallerKey
from agent_service.ports import KeyVerifier, TenantGuard
from hisar_core.errors import AppError


class CallerService:
    """Anahtar → doğrulanmış çağıran: LiteLLM'de geçerli VE kiracısı etkin (docs/03)."""

    def __init__(self, verifier: KeyVerifier, guard: TenantGuard) -> None:
        self._verifier, self._guard = verifier, guard

    async def authenticate(self, key: str) -> CallerKey:
        caller = await self._verifier.verify(key)
        if not await self._guard.is_active(caller.tenant_id):
            raise AppError("tenant_not_active", 403, "Kiracı hesabı etkin değil")
        return caller
