import logging
from collections.abc import Awaitable, Callable
from functools import partial
from typing import Any

from hisar_core.crypto import CryptoError
from hisar_core.errors import AppError, Shared
from hisar_core.gateway_errors import block_error
from hisar_core.json_values import as_array, as_object, is_array, is_object
from hisar_core.limits import Limit
from hisar_core.metrics import GUARD_CHECKS
from modules.guard.contract import GuardRules, GuardServiceUnavailableError, Outcome, Side
from modules.harness.domain.caller import CallerKey
from modules.harness.domain.chat import ChatOutcome, Completion, Stream
from modules.harness.domain.context import input_budget
from modules.harness.domain.guard_args import ToolArgsGuard, check_argument_text
from modules.harness.domain.token_cap import apply_output_cap
from modules.harness.ports import ModelGateway, TenantLimits
from modules.harness.services.token_budget import TOKEN_COUNTER
from modules.inference.contract import Model, ModelState

log = logging.getLogger("hisar.agent")
Handler = Callable[..., Awaitable[ChatOutcome]]          # (caller, body, *, protocol) → sonuç
# Kapalı / emekli müşteri modeli (ADR-099 ek 1, ADR-095 madde 1): emeklide yerine geçen ad `details[0].issue`'da
_RETIRED = ("model_retired", 410)
_DISABLED = ("model_disabled", 503, "Bu model şu an kapalı")


class ChatService:
    """`model` alanına göre isteği yönlendirir (docs/03 agent-service).

    Yönlendirme bir kayıt defteridir: yeni tür (ör. 1.5'te asistan çalıştırıcısı)
    `register_prefix` ile eklenir, bu sınıfın gövdesi değişmez.
    """

    def __init__(self, models: ModelGateway, limits: TenantLimits,
                 context_of: Callable[[str], int | None] = lambda name: None,
                 inactive_of: Callable[[str], Model | None] = lambda name: None,
                 guard_rules: GuardRules | None = None) -> None:
        """`context_of`: model adı → bağlam (token); düz model çağrısında girdi bütçesi (ADR-032).
        `inactive_of`: model adı → beklemedeki ya da emekli model (açık / bilinmeyen ad None; inference kataloğu).
        `guard_rules`: kurum varsayılan profilinin kuralları (KS 13b; cevaptaki araç argümanı, yoksa denetim yok)."""
        self._models, self._limits, self._context_of, self._inactive_of = models, limits, context_of, inactive_of
        self._guard_rules = guard_rules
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
        self._reject_inactive(str(body.get("model", "")))
        tools = body.get("tools")
        if tools is not None and (not is_array(tools) or any(
                not is_object(t) or t.get("type") != "function" for t in tools)):
            # LiteLLM'in "mcp" araç türü, bağlı sistemlerin araçlarını müşterinin anahtarıyla onaysız çalıştırır;
            # MCP yalnızca asistan üzerinden (salt okunur + onaylı yazma, ADR-021/040)
            raise AppError("validation_error", 422, "Yalnızca function türünde araç tanımlanabilir")
        if body.get("functions") is not None or body.get("function_call") is not None:
            # Eski OpenAI alanları araç argümanı denetimini atlatmasın (KS 13b; yukarıdaki `mcp` reddi emsali)
            raise AppError("validation_error", 422, "functions / function_call desteklenmez; tools kullanın")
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
        guard = await self._tool_guard(caller, tools)
        if body.get("stream"):
            return Stream(await (self._models.open_stream(caller, body, tool_args=guard) if guard is not None
                                 else self._models.open_stream(caller, body)))
        data = await self._models.complete(caller, body)
        return Completion(_guard_completion(data, guard) if guard is not None else data)

    # YAMA(TL izni: docs/denetim/2026-12-09-yama-izni-ks-arac-argumani.md) — kaldırma en geç 2027-03-31 ya da LiteLLM
    # cevaptaki araç argümanını dönüştürdüğünde (geçit yoluna taşınır)
    async def _tool_guard(self, caller: CallerKey, tools: object) -> ToolArgsGuard | None:
        """Araç tanımlı düz model isteğinde cevaptaki argümanın denetimi: kurum varsayılan profili (asistansız çağrı,
        geçitle aynı seçim). Kurallar alınamazsa (K3) denetimsiz sürer, `unchecked` ve uyarı."""
        if self._guard_rules is None or not tools:
            return None
        try:
            snapshot = await self._guard_rules.rules(caller.tenant_id, None, semantic=True)
        except (GuardServiceUnavailableError, AppError, CryptoError):   # K3: servis ya da kasa imzası
            log.warning("guard.rules_unavailable", extra={"tenant_id": str(caller.tenant_id)})
            GUARD_CHECKS.labels("rules", Side.OUTPUT.value, Outcome.UNCHECKED.value).inc()
            return None
        return partial(check_argument_text, snapshot=snapshot)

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


def _guard_completion(data: dict[str, Any], guard: ToolArgsGuard) -> dict[str, Any]:
    """YAMA (yukarıdaki izin): akışsız cevapta `choices[*].message.tool_calls[*].function.arguments` maskelenir;
    ENGEL'de `content_blocked` (geçidin cevap engeliyle aynı hata)."""
    for choice in as_array(data.get("choices")):
        for call in as_array(as_object(as_object(choice).get("message")).get("tool_calls")):
            fn = as_object(as_object(call).get("function"))
            checked = guard(str(fn.get("arguments") or ""))
            if checked.blocked is not None:
                raise block_error(checked.blocked.block_label)
            fn["arguments"] = checked.value
    return data
