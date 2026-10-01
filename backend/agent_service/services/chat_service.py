from collections.abc import Awaitable, Callable

from agent_service.domain.caller import CallerKey
from agent_service.domain.chat import ChatOutcome, Completion, Stream
from agent_service.ports import ModelGateway
from hisar_core.errors import AppError

Handler = Callable[[CallerKey, dict], Awaitable[ChatOutcome]]


class ChatService:
    """`model` alanına göre isteği yönlendirir (docs/03 agent-service).

    Yönlendirme bir kayıt defteridir: yeni tür (ör. 1.5'te asistan çalıştırıcısı)
    `register_prefix` ile eklenir, bu sınıfın gövdesi değişmez.
    """

    def __init__(self, models: ModelGateway) -> None:
        self._models = models
        self._prefixed: dict[str, Handler] = {}

    def register_prefix(self, prefix: str, handler: Handler) -> None:
        self._prefixed[prefix] = handler

    async def run(self, caller: CallerKey, body: dict) -> ChatOutcome:
        model = str(body.get("model", ""))
        for prefix, handler in self._prefixed.items():
            if model.startswith(prefix):
                return await handler(caller, body)
        return await self._passthrough(caller, body)

    async def _passthrough(self, caller: CallerKey, body: dict) -> ChatOutcome:
        """Düz model adı: LiteLLM'e aynen, müşterinin anahtarıyla."""
        if body.get("stream"):
            return Stream(await self._models.open_stream(caller, body))
        return Completion(await self._models.complete(caller, body))


async def assistant_not_available(caller: CallerKey, body: dict) -> ChatOutcome:
    """Asistan tablosu ve ajan döngüsü 1.5'te; o zamana kadar hiçbir asistan yok."""
    raise AppError("assistant_not_found", 404, "Asistan bulunamadı")
