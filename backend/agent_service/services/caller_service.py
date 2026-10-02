from agent_service.domain.caller import CallerKey
from agent_service.ports import KeyVerifier, TenantGuard
from hisar_core.errors import AppError


class CallerService:
    """Anahtar → doğrulanmış çağıran (docs/03):
    LiteLLM'de geçerli + takımı, iddia ettiği kiracının takımı (Z9) + kiracı etkin.
    """

    def __init__(self, verifier: KeyVerifier, guard: TenantGuard) -> None:
        self._verifier, self._guard = verifier, guard

    async def authenticate(self, key: str) -> CallerKey:
        caller = await self._verifier.verify(key)
        binding = await self._guard.binding(caller.tenant_id)
        if binding is None or caller.team_id is None or binding[1] != caller.team_id:
            # metadata.tenant_id değiştirilebilir bir iddiadır; bağ LiteLLM takımıyla kurulur
            raise AppError("key_not_bound_to_tenant", 403, "Anahtar bir kiracıya bağlı değil")
        if binding[0] != "active":
            raise AppError("tenant_not_active", 403, "Kiracı hesabı etkin değil")
        return caller
