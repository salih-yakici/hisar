from collections.abc import Awaitable, Callable
from functools import partial
from typing import Any

from hisar_core.errors import AppError, Shared
from hisar_core.json_values import is_array, is_object
from hisar_core.limits import Limit
from modules.harness.domain.caller import CallerKey
from modules.harness.domain.chat import ChatOutcome, Completion, Stream
from modules.harness.domain.context import input_budget
from modules.harness.domain.token_cap import apply_output_cap
from modules.harness.ports import ModelGateway, TenantLimits
from modules.harness.services.image_input import ImageInput
from modules.harness.services.token_budget import TOKEN_COUNTER
from modules.inference.contract import Model, ModelState, VisionSpec

Handler = Callable[..., Awaitable[ChatOutcome]]          # (caller, body, *, protocol) → sonuç
# Kapalı / emekli müşteri modeli (ADR-099 ek 1, ADR-095 madde 1): emeklide yerine geçen ad `details[0].issue`'da
_RETIRED = ("model_retired", 410)
_DISABLED = ("model_disabled", 503, "Bu model şu an kapalı")
# İstek başına model işleyici / şablon ayarı (GR, security koşul 4): piksel tavanını ve sohbet şablonunu atlatabilir;
# düz model yolunda kabul edilmez (asistan yolu gövdeyi modele geçirmez)
_PROCESSOR_FIELDS = ("mm_processor_kwargs", "media_io_kwargs", "chat_template", "chat_template_kwargs", "vllm_xargs",
                     "extra_body")


class ChatService:
    """`model` alanına göre isteği yönlendirir (docs/03 agent-service).

    Yönlendirme bir kayıt defteridir: yeni tür (ör. 1.5'te asistan çalıştırıcısı)
    `register_prefix` ile eklenir, bu sınıfın gövdesi değişmez.
    """

    def __init__(self, models: ModelGateway, limits: TenantLimits,
                 context_of: Callable[[str], int | None] = lambda name: None,
                 inactive_of: Callable[[str], Model | None] = lambda name: None,
                 vision_of: Callable[[str], VisionSpec | None] = lambda name: None,
                 images: ImageInput | None = None) -> None:
        """`context_of`: model adı → bağlam (token); düz model çağrısında girdi bütçesi (ADR-032).
        `inactive_of`: model adı → beklemedeki ya da emekli model (açık / bilinmeyen ad None; inference kataloğu).
        `vision_of`: model adı → resim girdisi yeteneği (GR; görmesiz ya da bilinmeyen ad None). `images`: resim
        kuralı (temizleyiciyle); verilmezse resim kabul edilmez (biçim ve kurum denetimi yine yapılır)."""
        self._models, self._limits, self._context_of, self._inactive_of = models, limits, context_of, inactive_of
        self._vision_of, self._images = vision_of, images or ImageInput(limits)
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
        if caller.is_phone and model != f"assistant:{caller.phone_assistant}":
            # Telefon anahtarı (TEL): yalnızca numaraya bağlı asistanın yayın sürümü; bağ anahtar üst verisinden
            raise AppError("model_not_allowed", 403, "Bu anahtar yalnızca bağlı asistanı çağırabilir")
        # Resim (GR): biçim ve kurum anahtarı her yolda, yönlendirmeden önce; parça dizisi yalnızca müşteri API
        # anahtarı ve OpenAI biçimiyle (portal sohbeti, gömme, telefon, görev ve Agent Protocol metin)
        await self._images.screen(caller, body, parts_allowed=protocol == "openai" and caller.purpose is None)
        for prefix, handler in self._prefixed.items():
            if model.startswith(prefix):
                return await handler(caller, body, protocol=protocol)
        return await self._passthrough(caller, body)

    async def _passthrough(self, caller: CallerKey, body: dict[str, Any]) -> ChatOutcome:
        """Düz model adı: LiteLLM'e aynen, müşterinin anahtarıyla. Girdi bütçeyi aşıyorsa modele gitmeden ret
        (ADR-032): kırpmak istemcinin geçmişini sessizce değiştirmek olur."""
        self._reject_inactive(str(body.get("model", "")))
        tools = body.get("tools")
        if tools is not None and (not is_array(tools) or any(
                not is_object(t) or t.get("type") != "function" for t in tools)):
            # LiteLLM'in "mcp" araç türü, bağlı sistemlerin araçlarını müşterinin anahtarıyla onaysız çalıştırır;
            # MCP yalnızca asistan üzerinden (salt okunur + onaylı yazma, ADR-021/040)
            raise AppError("validation_error", 422, "Yalnızca function türünde araç tanımlanabilir")
        if body.get("functions") is not None or body.get("function_call") is not None:
            # Eski OpenAI araç alanları: geçidin araç argümanı denetimini (ENGEL) atlatırdı (KS, TL kararı
            # docs/denetim/2026-12-09-tl-karar-KS-functions.md); yalnızca `tools` / `tool_choice`
            raise AppError("validation_error", 422, "functions / function_call desteklenmez; tools kullanın")
        if refused := next((f for f in _PROCESSOR_FIELDS if f in body), None):
            raise AppError("validation_error", 422, "Bu alan desteklenmez",
                           [{"field": refused, "issue": "not_supported"}])
        vision = self._vision_of(str(body.get("model", "")))
        body = await self._images.admit(caller, body, vision)
        context = self._context_of(str(body.get("model", "")))
        messages = messages if is_array(messages := body.get("messages")) else []
        if context is not None:
            cap = await self._limits.get(caller.tenant_id, Limit.REQUEST_INPUT_TOKENS)
            budget = input_budget(context, int(body.get("max_tokens") or 0), cap)
            try:
                # resim başına katalogdaki ölçülen tahmin (çerçevenin 85 varsayılanı değil; GR)
                counter = partial(TOKEN_COUNTER, tokens_per_image=vision.image_tokens) if vision else TOKEN_COUNTER
                used = counter([m for m in messages if is_object(m)])
            except (ValueError, TypeError, KeyError):
                # çerçeve iletiye çeviremedi (rol / araç çağrısı biçimi): model sunucusuna gitmeden biçim hatası
                raise AppError("validation_error", 422, "İleti biçimi geçersiz") from None
            if used > budget:
                raise AppError.shared(Shared.CONTEXT_TOO_LONG,
                                      f"İletiler modelin bağlam sınırını aşıyor (en çok ~{budget} token girdi)")
        if body.get("stream"):
            return Stream(await self._models.open_stream(caller, body))
        return Completion(await self._models.complete(caller, body))

    def _reject_inactive(self, name: str) -> None:
        """Müşteri modelinin kapalı / emekli adı geçide gitmeden açık hatayla döner (akışlı ve akışsız aynı yerde).
        `customer = false` model bugünkü yoldan gider: iç modelin varlığı açığa çıkmaz, yerine geçen ad aranmaz."""
        model = self._inactive_of(name)
        if model is None or not model.customer:
            return
        if model.state is ModelState.RETIRED:
            replacement = model.replacement or ""
            raise AppError(*_RETIRED, f"Bu model kullanımdan kaldırıldı; yerine {replacement} kullanın",
                           [{"field": "model", "issue": replacement}])
        raise AppError(*_DISABLED)
