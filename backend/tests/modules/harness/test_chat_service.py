"""ChatService: yönlendirme kararları, HTTP ve LiteLLM olmadan."""
import uuid
from collections.abc import AsyncIterator
from datetime import date

import pytest

from hisar_core.errors import AppError
from hisar_core.limits import Limit
from modules.harness.domain.caller import CallerKey
from modules.harness.domain.chat import Completion, Stream
from modules.harness.services.chat_service import ChatService
from modules.inference.contract import Model, ModelKind, ModelState
from tests.agent_service.fakes import FakeTenantLimits

CALLER = CallerKey(key="sk-acme", tenant_id=uuid.uuid4(), alias="acme")


async def assistant_not_available(caller: CallerKey, body: dict, *, protocol: str = "openai"):
    """Önek işleyicisi sahtesi (gerçeği AgentRunner.handle)."""
    raise AppError("assistant_not_found", 404, "Asistan bulunamadı")


class FakeModelGateway:
    """ModelGateway port'unun sahtesi: hangi anahtarla ne çağrıldığını kaydeder."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, CallerKey, dict]] = []

    async def complete(self, caller: CallerKey, body: dict) -> dict:
        self.calls.append(("complete", caller, body))
        return {"choices": [{"message": {"content": "Ankara"}}]}

    async def open_stream(self, caller: CallerKey, body: dict) -> AsyncIterator[bytes]:
        self.calls.append(("stream", caller, body))

        async def chunks():
            yield b"data: [DONE]\n\n"

        return chunks()


@pytest.fixture
def models():
    return FakeModelGateway()


@pytest.fixture
def limits():
    return FakeTenantLimits({CALLER.tenant_id: {Limit.REQUEST_OUTPUT_TOKENS: 100}})


@pytest.fixture
def chat(models, limits):
    service = ChatService(models, limits)
    service.register_prefix("assistant:", assistant_not_available)
    return service


async def test_plain_model_passes_through_with_caller(chat, models):
    outcome = await chat.run(CALLER, {"model": "strong", "messages": []})
    assert isinstance(outcome, Completion)
    # Sınır verilmemişse kiracı tavanı yazılır (docs/11)
    assert models.calls == [("complete", CALLER, {"model": "strong", "messages": [], "max_tokens": 100})]


async def test_stream_flag_selects_stream(chat, models):
    outcome = await chat.run(CALLER, {"model": "medium", "stream": True})
    assert isinstance(outcome, Stream)
    assert [c async for c in outcome.chunks] == [b"data: [DONE]\n\n"]
    assert models.calls[0][0] == "stream"


async def test_assistant_prefix_never_reaches_model(chat, models):
    with pytest.raises(AppError) as exc:
        await chat.run(CALLER, {"model": "assistant:sozlesme"})
    assert exc.value.code == "assistant_not_found"
    assert models.calls == []


async def test_new_route_is_a_registration_not_a_code_change(chat, models):
    """O ilkesi: yeni tür kayıtla eklenir; ChatService gövdesi değişmez."""
    seen = []

    async def runner(caller, body, *, protocol="openai"):
        seen.append((caller, body["model"]))
        return Completion({"ok": True})

    chat.register_prefix("tool:", runner)
    outcome = await chat.run(CALLER, {"model": "tool:hesap"})
    assert outcome == Completion({"ok": True})
    assert seen == [(CALLER, "tool:hesap")]
    assert models.calls == []


@pytest.mark.parametrize("field", ["max_tokens", "max_completion_tokens"])
async def test_request_above_tenant_cap_rejected(chat, models, field):
    with pytest.raises(AppError) as exc:
        await chat.run(CALLER, {"model": "strong", field: 101})
    assert exc.value.code == "request_token_limit_exceeded"
    assert models.calls == []


async def test_request_within_cap_kept_as_is(chat, models):
    await chat.run(CALLER, {"model": "strong", "max_tokens": 50})
    assert models.calls[0][2]["max_tokens"] == 50


async def test_cap_is_per_tenant(models):
    """Aynı istek, tavanı farklı kiracıda farklı sonuç verir — değer yapılandırmadan."""
    other = CallerKey(key="sk-globex", tenant_id=uuid.uuid4(), alias="globex")
    chat = ChatService(models, FakeTenantLimits({CALLER.tenant_id: {Limit.REQUEST_OUTPUT_TOKENS: 100}}))
    await chat.run(other, {"model": "strong", "max_tokens": 5000})       # varsayılan 8000
    with pytest.raises(AppError):
        await chat.run(CALLER, {"model": "strong", "max_tokens": 5000})  # kiracı tavanı 100


async def test_plain_model_over_context_is_rejected_not_truncated(models):
    """ADR-032: düz modelde istemcinin geçmişi sessizce kırpılmaz; sığmıyorsa modele gitmeden ret."""
    limits = FakeTenantLimits({CALLER.tenant_id: {Limit.REQUEST_OUTPUT_TOKENS: 1000}})
    svc = ChatService(models, limits, context_of=lambda name: 4096 if name == "hisar-kucuk" else None)
    long = {"model": "hisar-kucuk", "messages": [{"role": "user", "content": "x" * 9000}]}
    with pytest.raises(AppError) as e:
        await svc.run(CALLER, long)
    assert e.value.code == "context_too_long" and models.calls == []
    await svc.run(CALLER, {"model": "hisar-kucuk", "messages": [{"role": "user", "content": "kısa"}]})
    await svc.run(CALLER, {**long, "model": "bilinmeyen"})                # bağlamı bilinmiyor: geçit karar verir
    assert len(models.calls) == 2


@pytest.mark.parametrize("message", [{"role": "robot", "content": "x"}, {"content": "rolsüz"},
                                     {"role": "assistant", "content": "", "tool_calls": [{"function": {}}]}])
async def test_plain_model_malformed_message_is_validation_error(models, message):
    """DZ4 adım 7: çerçevenin sayıcısı iletiye çeviremezse 500 değil biçim hatası; modele gitmez."""
    limits = FakeTenantLimits({CALLER.tenant_id: {Limit.REQUEST_OUTPUT_TOKENS: 1000}})
    svc = ChatService(models, limits, context_of=lambda name: 4096)
    with pytest.raises(AppError) as e:
        await svc.run(CALLER, {"model": "hisar-kucuk", "messages": [message]})
    assert (e.value.code, e.value.status) == ("validation_error", 422) and models.calls == []


RETIRED_ON = date(2027, 1, 15)
INACTIVE = {m.name: m for m in [
    Model("eski-14b", "hisar-eski-14b", ModelKind.CHAT, True, state=ModelState.RETIRED,
          replacement="hisar-qwen3.8-27b", retired_on=RETIRED_ON),
    Model("yedek-27b", "hisar-yedek-27b", ModelKind.CHAT, True, state=ModelState.STANDBY),
    Model("eski-guard", "hisar-eski-guard", ModelKind.CHAT, False, state=ModelState.RETIRED, retired_on=RETIRED_ON),
    Model("yedek-guard", "hisar-yedek-guard", ModelKind.CHAT, False, state=ModelState.STANDBY),
]}


@pytest.fixture
def inactive_chat(models, limits):
    """Katalog sahtesi: `inactive_of` beklemedeki / emekli modeli adıyla verir (gerçeği `ModelCatalog.inactive_model`)."""
    return ChatService(models, limits, inactive_of=INACTIVE.get)


@pytest.mark.parametrize("stream", [False, True])
async def test_retired_customer_model_is_410_with_replacement(inactive_chat, models, stream):
    """MY K3: emekli müşteri modeli geçide gitmez; yerine geçen dışa görünen ad ayrıntıda (akışlı ve akışsız aynı)."""
    with pytest.raises(AppError) as e:
        await inactive_chat.run(CALLER, {"model": "hisar-eski-14b", "messages": [], "stream": stream})
    assert (e.value.code, e.value.status) == ("model_retired", 410)
    assert e.value.details == [{"field": "model", "issue": "hisar-qwen3.8-27b"}]
    assert "hisar-qwen3.8-27b" in e.value.message
    assert models.calls == []


@pytest.mark.parametrize("stream", [False, True])
async def test_standby_customer_model_is_503_disabled(inactive_chat, models, stream):
    with pytest.raises(AppError) as e:
        await inactive_chat.run(CALLER, {"model": "hisar-yedek-27b", "messages": [], "stream": stream})
    assert (e.value.code, e.value.status, e.value.details) == ("model_disabled", 503, [])
    assert models.calls == []


@pytest.mark.parametrize("stream", [False, True])
@pytest.mark.parametrize("name", ["hisar-eski-guard", "hisar-yedek-guard", "hisar-bilinmeyen"])
async def test_internal_inactive_and_unknown_names_take_todays_path(inactive_chat, models, stream, name):
    """`customer = false` kapalı / emekli model ve bilinmeyen ad geçide gider (iç modelin varlığı açığa çıkmaz)."""
    await inactive_chat.run(CALLER, {"model": name, "messages": [], "stream": stream})
    assert [(kind, body["model"]) for kind, _, body in models.calls] == [("stream" if stream else "complete", name)]


@pytest.mark.parametrize("stream", [False, True])
@pytest.mark.parametrize("legacy", [{"functions": [{"name": "kayit", "parameters": {}}]}, {"function_call": "auto"}])
async def test_legacy_functions_fields_are_rejected_before_the_model(chat, models, legacy, stream):
    """Eski OpenAI araç alanları (`functions` / `function_call`) geçidin araç argümanı denetimini (ENGEL) atlatırdı
    (KS, TL kararı docs/denetim/2026-12-09-tl-karar-KS-functions.md): modele gitmeden 422; yerine `tools`."""
    with pytest.raises(AppError) as e:
        await chat.run(CALLER, {"model": "strong", "stream": stream, "messages": []} | legacy)
    assert (e.value.code, e.value.status) == ("validation_error", 422) and models.calls == []
