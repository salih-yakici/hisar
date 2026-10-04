from collections.abc import Awaitable, Callable

from agent_service.domain.caller import CallerKey
from agent_service.domain.chat import ChatOutcome, Completion, Stream
from agent_service.domain.token_cap import apply_output_cap
from agent_service.ports import ModelGateway, TenantLimits
from hisar_core.errors import AppError
from hisar_core.limits import Limit

Handler = Callable[[CallerKey, dict], Awaitable[ChatOutcome]]


class ChatService:
    """`model` alanına göre isteği yönlendirir (docs/03 agent-service).

    Yönlendirme bir kayıt defteridir: yeni tür (ör. 1.5'te asistan çalıştırıcısı)
    `register_prefix` ile eklenir, bu sınıfın gövdesi değişmez.
    """

    def __init__(self, models: ModelGateway, limits: TenantLimits) -> None:
        self._models, self._limits = models, limits
        self._prefixed: dict[str, Handler] = {}

    def register_prefix(self, prefix: str, handler: Handler) -> None:
        self._prefixed[prefix] = handler

    async def run(self, caller: CallerKey, body: dict) -> ChatOutcome:
        cap = await self._limits.get(caller.tenant_id, Limit.REQUEST_OUTPUT_TOKENS)
        body = apply_output_cap(body, cap)
        model = str(body.get("model", ""))
        if caller.is_embed and model != f"assistant:{caller.embed_assistant}":
            # Gömme anahtarı (ADR-020) yalnızca kendi asistanını çağırır: düz model ya da başka asistan yok
            raise AppError("model_not_allowed", 403, "Bu anahtar yalnızca gömülü asistanı çağırabilir")
        for prefix, handler in self._prefixed.items():
            if model.startswith(prefix):
                return await handler(caller, body)
        return await self._passthrough(caller, body)

    async def _passthrough(self, caller: CallerKey, body: dict) -> ChatOutcome:
        """Düz model adı: LiteLLM'e aynen, müşterinin anahtarıyla."""
        if body.get("stream"):
            return Stream(await self._models.open_stream(caller, body))
        return Completion(await self._models.complete(caller, body))
