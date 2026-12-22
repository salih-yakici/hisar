"""Resim ara katmanı (GR; docs/07 › Resim girdisi, ADR-041): resmin baytı yalnızca kök koşunun ana model çağrısında
eklenir — çerçevenin `wrap_model_call` kancası, istek `ModelRequest.override` ile (§6.1 Ç1–Ç3).

Durumdaki iletiler (checkpoint) yalnızca ad yer tutucusunu (`[resim n]`) taşır; bayt istek belleğinde
(`RunContext.images`, `runtime.context`). Katman `HisarMiddleware`'in içinde, model çağıran katmanların en içinde
kurulur: yedek model (`HisarMiddleware` modeli değiştirir), çağrılan model ana model değilse yer tutucu kalır. Öteki
çağrılar (arama ön kararı, bağlam özeti, planlayıcı, alt görev, alt asistan) bu kancadan geçmez ya da kendi
grafiklerinde bu katmanı taşımaz: varsayılan güvenli. Tek resim ekleyen bu katmandır; araç / MCP / beceri / sandbox
çıktısı metin olarak gider (`gateway_model.to_openai`). Düşünme içeriği taşınmaz (security koşul 14)."""
from __future__ import annotations

from collections.abc import Awaitable, Callable, Sequence
from typing import Any, cast

from langchain.agents.middleware import AgentMiddleware, ModelRequest
from langchain_core.messages import AnyMessage, HumanMessage
from langgraph.runtime import Runtime

from modules.harness.domain.image_input import PLACEHOLDER, webp_address
from modules.harness.domain.run_context import RunContext
from modules.harness.domain.run_images import RunImages


def with_image_parts(messages: Sequence[AnyMessage], images: RunImages) -> list[AnyMessage]:
    """Gönderilecek her resim, yer tutucusunu taşıyan en son kullanıcı iletisine (metinden sonra) parça olarak.
    Girdi değişmez; yer tutucusu bulunmayan (özetlenmiş, kesilmiş) resim eklenmez."""
    pending = {i.number: i.data for i in images.sent() if i.data is not None}
    out = list(messages)
    for at in range(len(out) - 1, -1, -1):
        message = out[at]
        if not pending:
            break
        if not isinstance(message, HumanMessage) or not isinstance(message.content, str):
            continue
        numbers = [n for n in dict.fromkeys(int(x) for x in PLACEHOLDER.findall(message.content)) if n in pending]
        if numbers:
            parts: list[str | dict[Any, Any]] = [{"type": "text", "text": message.content}]
            parts += [{"type": "image_url", "image_url": {"url": webp_address(pending.pop(n))}} for n in numbers]
            out[at] = message.model_copy(update={"content": parts})
    return out


class ImageLayer(AgentMiddleware):
    """`model`: kök koşunun ana modeli (`create_agent`'a verilen nesne); başka model çağrısında resim eklenmez."""

    def __init__(self, model: Any) -> None:
        super().__init__()
        self._model = model

    async def awrap_model_call(self, request: ModelRequest, handler: Callable[[ModelRequest], Awaitable[Any]]) -> Any:
        context = cast(Runtime[RunContext | None], request.runtime).context
        images = context.images if context is not None else None
        if images is None or not images.sent() or request.model is not self._model:
            return await handler(request)
        return await handler(request.override(messages=with_image_parts(request.messages, images)))
