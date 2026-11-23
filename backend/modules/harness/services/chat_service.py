from collections.abc import Awaitable, Callable
from typing import Any

from hisar_core.errors import AppError, Shared
from hisar_core.limits import Limit
from modules.harness.domain.caller import CallerKey
from modules.harness.domain.chat import ChatOutcome, Completion, Stream
from modules.harness.domain.context import input_budget
from modules.harness.domain.json_shapes import is_array, is_object
from modules.harness.domain.token_cap import apply_output_cap
from modules.harness.ports import ModelGateway, TenantLimits
from modules.harness.services.token_budget import TOKEN_COUNTER

Handler = Callable[..., Awaitable[ChatOutcome]]          # (caller, body, *, protocol) → sonuç


class ChatService:
    """`model` alanına göre isteği yönlendirir (docs/03 agent-service).

    Yönlendirme bir kayıt defteridir: yeni tür (ör. 1.5'te asistan çalıştırıcısı)
    `register_prefix` ile eklenir, bu sınıfın gövdesi değişmez.
    """

    def __init__(self, models: ModelGateway, limits: TenantLimits,
                 context_of: Callable[[str], int | None] = lambda name: None) -> None:
        """`context_of`: model adı → bağlam (token); düz model çağrısında girdi bütçesi (ADR-032)."""
        self._models, self._limits, self._context_of = models, limits, context_of
        self._prefixed: dict[str, Handler] = {}

    def register_prefix(self, prefix: str, handler: Handler) -> None:
        self._prefixed[prefix] = handler

    async def run(self, caller: CallerKey, body: dict[str, Any], protocol: str = "openai") -> ChatOutcome:
        """`protocol`: akışın tel biçimi (domain/run_stream.py); "agent" yalnızca önekli işleyicilerde."""
        cap = await self._limits.get(caller.tenant_id, Limit.REQUEST_OUTPUT_TOKENS)
        body = apply_output_cap(body, cap)
        model = str(body.get("model", ""))
        if caller.is_embed and model not in (f"assistant:{caller.embed_assistant}",
                                             f"assistant:{caller.embed_assistant}@test"):
            # Gömme anahtarı (ADR-020) yalnızca kendi asistanını çağırır (üretim ya da test ortamı, ADR-047): düz
            # model, başka asistan ya da sabit sürüm yok
            raise AppError("model_not_allowed", 403, "Bu anahtar yalnızca gömülü asistanı çağırabilir")
        for prefix, handler in self._prefixed.items():
            if model.startswith(prefix):
                return await handler(caller, body, protocol=protocol)
        return await self._passthrough(caller, body)

    async def _passthrough(self, caller: CallerKey, body: dict[str, Any]) -> ChatOutcome:
        """Düz model adı: LiteLLM'e aynen, müşterinin anahtarıyla. Girdi bütçeyi aşıyorsa modele gitmeden ret
        (ADR-032): kırpmak istemcinin geçmişini sessizce değiştirmek olur."""
        tools = body.get("tools")
        if tools is not None and (not is_array(tools) or any(
                not is_object(t) or t.get("type") != "function" for t in tools)):
            # LiteLLM'in "mcp" araç türü, bağlı sistemlerin araçlarını müşterinin anahtarıyla onaysız çalıştırır;
            # MCP yalnızca asistan üzerinden (salt okunur + onaylı yazma, ADR-021/040)
            raise AppError("validation_error", 422, "Yalnızca function türünde araç tanımlanabilir")
        context = self._context_of(str(body.get("model", "")))
        messages = messages if is_array(messages := body.get("messages")) else []
        if context is not None:
            cap = await self._limits.get(caller.tenant_id, Limit.REQUEST_INPUT_TOKENS)
            budget = input_budget(context, int(body.get("max_tokens") or 0), cap)
            try:
                used = TOKEN_COUNTER([m for m in messages if is_object(m)])
            except (ValueError, TypeError, KeyError):
                # çerçeve iletiye çeviremedi (rol / araç çağrısı biçimi): model sunucusuna gitmeden biçim hatası
                raise AppError("validation_error", 422, "İleti biçimi geçersiz") from None
            if used > budget:
                raise AppError.shared(Shared.CONTEXT_TOO_LONG,
                                      f"İletiler modelin bağlam sınırını aşıyor (en çok ~{budget} token girdi)")
        if body.get("stream"):
            return Stream(await self._models.open_stream(caller, body))
        return Completion(await self._models.complete(caller, body))
