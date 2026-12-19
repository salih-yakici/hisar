"""Aşama 0.3 kabul testleri: anahtar devri sözleşmesi (ADR-009, docs/03 agent-service)."""
import json
import tomllib
import uuid
from copy import deepcopy
from datetime import date
from pathlib import Path

import httpx
import pytest

from apps.agent_service.dependencies import (
    get_assistant_store,
    get_model_catalog,
    get_tenant_guard,
    get_tenant_limits,
)
from apps.agent_service.main import create_app
from hisar_core.config import INFRA_DIR
from modules.inference.domain.catalog import parse
from modules.studio.contract import GeneralAssistantSettings, GeneralAssistantSetup

from ..fakes import FakeTenantGuard, FakeTenantLimits

ACME = str(uuid.uuid4())

OTHER = str(uuid.uuid4())
TEAM = f"team-{ACME}"

KEYS = {
    "sk-acme": {"key_alias": "acme-prod", "team_id": TEAM, "metadata": {"tenant_id": ACME}},
    "sk-kotasiz": {"key_alias": "acme-bitti", "team_id": TEAM, "metadata": {"tenant_id": ACME}},
    "sk-hizli": {"key_alias": "acme-hizli", "team_id": TEAM, "metadata": {"tenant_id": ACME}},
    "sk-kiracisiz": {"key_alias": "sahipsiz", "team_id": TEAM, "metadata": {}},
    "sk-bozuk-kiraci": {"key_alias": "bozuk", "team_id": TEAM, "metadata": {"tenant_id": "acme"}},
    "sk-engelli": {"key_alias": "engelli", "team_id": TEAM, "metadata": {"tenant_id": ACME}, "blocked": True},
    # Z9: metadata başka kiracıyı iddia ediyor ama takım ACME'nin → reddedilmeli
    "sk-sahte-iddia": {"key_alias": "sahte", "team_id": TEAM, "metadata": {"tenant_id": OTHER}},
    "sk-takimsiz": {"key_alias": "takimsiz", "team_id": None, "metadata": {"tenant_id": ACME}},
    # ADR-020: gömme anahtarı yalnızca kendi asistanını çağırır
    "sk-gomme": {"key_alias": "acme/gomme-ik", "team_id": TEAM, "metadata": {
        "tenant_id": ACME, "purpose": "embed", "embed": {"assistant": "ik", "restricted": False}}},
    "sk-gomme-bozuk": {"key_alias": "acme/gomme-x", "team_id": TEAM, "metadata": {
        "tenant_id": ACME, "purpose": "embed"}},
}

COMPLETION = {"id": "c1", "object": "chat.completion",
              "choices": [{"index": 0, "message": {"role": "assistant", "content": "Ankara"}}]}
SSE = b'data: {"choices":[{"delta":{"content":"An"}}]}\n\ndata: {"choices":[{"delta":{"content":"kara"}}]}\n\ndata: [DONE]\n\n'


class _SSEStream(httpx.AsyncByteStream):
    """Gerçek akış gibi parça parça gelen SSE gövdesi."""

    async def __aiter__(self):
        for event in SSE.split(b"\n\n")[:-1]:
            yield event + b"\n\n"


class _Bytes(httpx.AsyncByteStream):
    def __init__(self, data: bytes) -> None:
        self._data = data

    async def __aiter__(self):
        yield self._data


def _completion(key: str, request: httpx.Request) -> httpx.Response:
    if key == "sk-kotasiz":       # LiteLLM 1.103 biçimi (ölçüldü): tip budget_exceeded, mesajda takım kimliği
        return httpx.Response(429, json={"error": {"message": f"Budget has been exceeded! Team={TEAM}",
                                                   "type": "budget_exceeded", "code": "429"}})
    if key == "sk-hizli":
        return httpx.Response(429, json={"error": {"message": "Rate limit exceeded", "code": "429"}})
    body = json.loads(request.content)
    text = json.dumps(body["messages"], ensure_ascii=False)
    refused = _refusal(text)
    if refused is not None:
        return refused
    if "TR330006100519786457841326" in text:      # sağlama koruyucusu: 200 + sentetik cevap (ADR-025)
        return _synthetic_block(body)
    if "taraf çıktı" in text:                      # KSD: cevap tarafı engeli, sentetik / akış biçiminde taraf ekiyle
        return _synthetic_block(body, "Content blocked: TCKN (output)")
    if "kurum metni çıktı" in text:                # KYR: cevap engeli, kurumun ret metniyle
        return _synthetic_block(body, f"Content blocked: TCKN (output): {OUTPUT_REFUSAL}")
    if body["model"] not in ("strong", "medium"):
        return httpx.Response(400, json={"error": {"message": "Invalid model name"}})
    if body.get("stream"):
        return httpx.Response(200, stream=_SSEStream(), headers={"content-type": "text/event-stream"})
    return httpx.Response(200, json=COMPLETION)


def _refusal(text: str) -> httpx.Response | None:
    if "kurum metni girdi" in text:                # KYR: Koruma Servisi girdi engeli, kurumun ret metniyle
        return httpx.Response(400, json={"error": {"message": f"Content blocked: GUARD_TOPIC (input): {INPUT_REFUSAL}",
                                                   "code": "400"}})
    if "taraf girdi" in text:                      # KSD: Koruma Servisi girdi engeli, taraf ekli ileti (adım 8)
        return httpx.Response(400, json={"error": {"message": "Content blocked: TCKN (input)", "code": "400"}})
    if "10000000146" in text or "gizli proje" in text:          # koruma kuralı engeli (ADR-019)
        kind = {"pattern": "tckn"} if "10000000146" in text else {}
        return httpx.Response(400, json={"error": {"message": "Content blocked: x detected", "code": "400",
                                                   "provider_specific_fields": kind}})
    if "çok uzun belge" in text:                   # vLLM bağlam aşımı (LiteLLM sarmalar)
        return httpx.Response(400, json={"error": {"type": "ContextWindowExceededError", "message":
                              "This model's maximum context length is 32768 tokens. iç ayrıntı"}})
    if "yavaş soru" in text:
        return httpx.Response(408, json={"error": {"message": "Request timed out. iç ayrıntı"}})
    return None


def _synthetic_block(body: dict, marker: str = "Content blocked: IBAN") -> httpx.Response:
    synthetic = {"choices": [{"index": 0, "finish_reason": "content_filter",
                              "message": {"role": "assistant", "content": marker}}]}
    if body.get("stream"):                   # LiteLLM'in gerçek biçimi: içerik ve bitiş ayrı olaylarda
        events = [{"choices": [{"index": 0, "delta": {"role": "assistant", "content": marker},
                                "finish_reason": None}]},
                  {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}]          # akışta "stop" (ölçüldü)
        body_bytes = b"".join(b"data: " + json.dumps(e).encode() + b"\n\n" for e in events) + b"data: [DONE]\n\n"
        return httpx.Response(200, stream=_Bytes(body_bytes), headers={"content-type": "text/event-stream"})
    return httpx.Response(200, json=synthetic)


class FakeLiteLLM:
    """Gelen her isteği (yol, anahtar) olarak kaydeder."""

    def __init__(self, down: bool = False) -> None:
        self.calls: list[tuple[str, str]] = []
        self.down = down

    def __call__(self, request: httpx.Request) -> httpx.Response:
        if self.down:
            raise httpx.ConnectError("bağlantı reddedildi")
        key = request.headers.get("authorization", "").removeprefix("Bearer ")
        self.calls.append((request.url.path, key))
        if key not in KEYS:
            return httpx.Response(401, json={"error": {"message": "Authentication Error"}})
        if request.url.path == "/key/info":
            return httpx.Response(200, json={"key": "hash", "info": KEYS[key]})
        if request.url.path == "/v1/chat/completions":
            return _completion(key, request)
        return httpx.Response(404)

    def keys_used_for(self, path: str) -> set[str]:
        return {k for p, k in self.calls if p == path}


@pytest.fixture
def litellm():
    return FakeLiteLLM()


GUARD = FakeTenantGuard()


def _app(litellm):
    """Sahte LiteLLM + sahte kısıtlar/kiracı durumu: API testleri canlı DB'ye bağlanmaz."""
    app = create_app(transport=httpx.MockTransport(litellm))
    app.dependency_overrides[get_tenant_limits] = lambda: FakeTenantLimits()
    app.dependency_overrides[get_tenant_guard] = lambda: GUARD
    app.dependency_overrides[get_assistant_store] = lambda: _NoAssistants()
    return app


class _NoAssistants:
    async def get(self, tenant_id, slug, version=None):
        self.asked = getattr(self, "asked", []) + [(slug, version)]
        return None

    async def general(self, tenant_id):
        return True, ""

    async def general_settings(self, tenant_id):
        return GeneralAssistantSetup(GeneralAssistantSettings())

    async def tenant_instructions(self, tenant_id):
        return getattr(self, "instructions", "")

    async def tenant_skills(self, tenant_id, slugs):
        self.skill_asks = getattr(self, "skill_asks", []) + [tuple(slugs)]
        return {k: v for k, v in getattr(self, "tenant_skill_map", {}).items() if k in slugs}


@pytest.fixture
async def client(litellm):
    app = _app(litellm)
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://agent") as c:
            yield c


def _chat(key: str | None, **body):
    headers = {"Authorization": f"Bearer {key}"} if key else {}
    payload = {"model": "strong", "messages": [{"role": "user", "content": "Başkent?"}], **body}
    return {"headers": headers, "json": payload}


async def test_model_call_uses_caller_key(client, litellm):
    """ADR-009'un özü: doğrulama da model çağrısı da müşterinin anahtarıyla."""
    r = await client.post("/v1/chat/completions", **_chat("sk-acme"))
    assert r.status_code == 200
    assert r.json()["choices"][0]["message"]["content"] == "Ankara"
    assert litellm.calls == [("/key/info", "sk-acme"), ("/v1/chat/completions", "sk-acme")]


async def test_streaming_relays_and_uses_caller_key(client, litellm):
    r = await client.post("/v1/chat/completions", **_chat("sk-acme", stream=True))
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/event-stream")
    assert r.content == SSE
    assert litellm.keys_used_for("/v1/chat/completions") == {"sk-acme"}


async def test_key_verified_on_every_request(client, litellm):
    """Önbellek yok: iptal edilen anahtar bir sonraki istekte düşer."""
    await client.post("/v1/chat/completions", **_chat("sk-acme"))
    await client.post("/v1/chat/completions", **_chat("sk-acme"))
    assert [p for p, _ in litellm.calls].count("/key/info") == 2


@pytest.mark.parametrize("headers", [{}, {"Authorization": "sk-acme"}, {"Authorization": "Bearer "}])
async def test_missing_key(client, litellm, headers):
    r = await client.post("/v1/chat/completions", headers=headers, json={"model": "strong", "messages": []})
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "missing_api_key"
    assert litellm.calls == []


@pytest.mark.parametrize(("key", "status", "code"), [
    ("sk-yok", 401, "invalid_api_key"),
    ("sk-engelli", 401, "invalid_api_key"),
    ("sk-kiracisiz", 403, "key_not_bound_to_tenant"),
    ("sk-bozuk-kiraci", 403, "key_not_bound_to_tenant"),
    ("sk-sahte-iddia", 403, "key_not_bound_to_tenant"),
    ("sk-takimsiz", 403, "key_not_bound_to_tenant"),
])
async def test_rejected_keys_never_reach_model(client, litellm, key, status, code):
    r = await client.post("/v1/chat/completions", **_chat(key))
    assert r.status_code == status
    assert r.json()["error"]["code"] == code
    assert litellm.keys_used_for("/v1/chat/completions") == set()


async def test_error_body_shape(client):
    r = await client.post("/v1/chat/completions", **_chat("sk-yok"))
    err = r.json()["error"]
    assert set(err) == {"code", "message", "request_id"}
    assert err["request_id"] == r.headers["x-request-id"]


@pytest.mark.parametrize("stream", [False, True])
async def test_budget_and_rate_limits_are_distinct(client, stream):
    """ADR-030: bütçe aşımı ayrı kod; LiteLLM'in ham mesajı (takım kimliği) müşteriye gitmez."""
    r = await client.post("/v1/chat/completions", **_chat("sk-kotasiz", stream=stream))
    assert (r.status_code, r.json()["error"]["code"]) == (429, "budget_exceeded")
    assert TEAM not in r.text
    r = await client.post("/v1/chat/completions", **_chat("sk-hizli", stream=stream))
    assert (r.status_code, r.json()["error"]["code"]) == (429, "quota_exceeded")


async def test_unknown_model_rejected(client):
    r = await client.post("/v1/chat/completions", **_chat("sk-acme", model="gpt-4o"))
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "gateway_rejected"
    assert "Invalid model name" not in r.text      # Ö9: ham LiteLLM mesajı sızmaz


@pytest.mark.parametrize("stream", [False, True])
@pytest.mark.parametrize("content,message", [
    ("TC kimlik numaram 10000000146", "İleti kurumun koruma kuralına takıldı (TCKN)"),
    ("gizli proje ne zaman?", "İleti kurumun koruma kuralına takıldı"),      # kelime yanıta yazılmaz
    ("IBAN'ım TR330006100519786457841326", "İleti kurumun koruma kuralına takıldı (IBAN)")])  # sentetik engel
async def test_guardrail_block_is_content_blocked(client, stream, content, message):
    body = {"model": "strong", "messages": [{"role": "user", "content": content}], "stream": stream}
    r = await client.post("/v1/chat/completions", json=body, headers={"Authorization": "Bearer sk-acme"})
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "content_blocked" and r.json()["error"]["message"] == message
    assert "gizli proje" not in r.text and "Content blocked" not in r.text
    # ADR-031: kural etiketi yapılandırılmış alanda; kelime engelinde yalnızca "word" (kelimenin kendisi asla)
    rule = message.rsplit("(", 1)[1].rstrip(")") if "(" in message else "word"
    assert r.json()["error"]["details"] == [{"field": "rule", "issue": rule}]


@pytest.mark.parametrize(("stream", "content", "side"), [
    (False, "taraf girdi: TC kimlik numaram", "input"),        # LiteLLM 400 "Content blocked: TCKN (input)"
    (True, "taraf girdi: TC kimlik numaram", "input"),         # akış başlamadan 400
    (False, "taraf çıktı: bir soru", "output"),                # sentetik 200 + "Content blocked: TCKN (output)"
    (True, "taraf çıktı: bir soru", "output")])                # akış biçiminde sentetik işaret
async def test_guardrail_block_names_the_side_in_details(client, stream, content, side):
    """KSD adım 8b (dış sözleşme): taraf ekli engel iletisi dış uçta `details`'e `side` olarak çıkar (rule'dan sonra);
    `message` eksiz biçimle aynı, ham "Content blocked" ve ek yanıtta yok. Eksiz biçim: yukarıdaki test (side yok)."""
    body = {"model": "strong", "messages": [{"role": "user", "content": content}], "stream": stream}
    r = await client.post("/v1/chat/completions", json=body, headers={"Authorization": "Bearer sk-acme"})
    assert r.status_code == 400
    error = r.json()["error"]
    assert error["code"] == "content_blocked" and error["message"] == "İleti kurumun koruma kuralına takıldı (TCKN)"
    assert error["details"] == [{"field": "rule", "issue": "TCKN"}, {"field": "side", "issue": side}]
    assert "Content blocked" not in r.text and "(input)" not in r.text and "(output)" not in r.text


INPUT_REFUSAL = "Bu konuda yardımcı olamıyorum (BT destek hattı: 1234)."     # parantez ve rakam: metin aynen
OUTPUT_REFUSAL = "Cevap verilemiyor."
TENANT_MARK = [{"field": "message", "issue": "tenant"}]


@pytest.mark.parametrize(("stream", "content", "details", "message", "mark"), [
    (False, "kurum metni girdi: unvanım", [{"field": "rule", "issue": "GUARD_TOPIC"}, {"field": "side", "issue": "input"}],
     INPUT_REFUSAL, TENANT_MARK),                                # LiteLLM 400, kurumun metni ekli
    (True, "kurum metni girdi: unvanım", [{"field": "rule", "issue": "GUARD_TOPIC"}, {"field": "side", "issue": "input"}],
     INPUT_REFUSAL, TENANT_MARK),                                # akış başlamadan 400
    (False, "kurum metni çıktı: bir soru", [{"field": "rule", "issue": "TCKN"}, {"field": "side", "issue": "output"}],
     OUTPUT_REFUSAL, TENANT_MARK),                               # sentetik 200 + işaret, content_filter bitişi
    (True, "kurum metni çıktı: bir soru", [{"field": "rule", "issue": "TCKN"}, {"field": "side", "issue": "output"}],
     "İleti kurumun koruma kuralına takıldı (TCKN)", [])])     # akış biçiminde sentetik işaret: metin düşer (KYR 17)
async def test_guardrail_block_with_tenant_refusal_carries_message_and_marker(client, stream, content, details, message,
                                                                               mark):
    """KYR adım 14 (dış sözleşme, ADR-104 Ek 6 madde 4): kurum profil için ret metni yazdıysa dış uçta `message` o
    metindir ve `details` sonunda `{field: "message", issue: "tenant"}`; kod ve HTTP durumu aynı. Ham "Content
    blocked" iletisi ve ek yanıtta yok. İşaretsiz biçim: yukarıdaki iki test (`message` sabit metin, işaret yok).
    KYR adım 17 (güvenilir kaynak): metin yalnızca geçidin kendi engel yanıtlarından (400, akış hata çerçevesi,
    `content_filter` bitişli akışsız yanıt); akıştaki içerik işareti modelin cevabından ayırt edilemez, orada `message`
    sabit metin, işaret yok."""
    body = {"model": "strong", "messages": [{"role": "user", "content": content}], "stream": stream}
    r = await client.post("/v1/chat/completions", json=body, headers={"Authorization": "Bearer sk-acme"})
    assert r.status_code == 400
    error = r.json()["error"]
    assert error["code"] == "content_blocked" and error["message"] == message
    assert error["details"] == [*details, *mark]
    assert "Content blocked" not in r.text and "(input)" not in r.text and "(output)" not in r.text
    if not mark:
        assert OUTPUT_REFUSAL not in r.text


@pytest.mark.parametrize("content,expected", [("çok uzun belge", (400, "context_too_long")),
                                              ("yavaş soru", (504, "model_timeout"))])
async def test_context_and_timeout_have_own_codes_without_raw_text(client, content, expected):
    body = {"model": "strong", "messages": [{"role": "user", "content": content}]}
    r = await client.post("/v1/chat/completions", json=body, headers={"Authorization": "Bearer sk-acme"})
    assert (r.status_code, r.json()["error"]["code"]) == expected
    assert "iç ayrıntı" not in r.text and "32768" not in r.text


async def test_request_id_from_caller_is_kept_only_in_safe_form(client):
    rid = "0123456789abcdef0123456789abcdef"
    r = await client.post("/v1/chat/completions", json=_chat("sk-acme")["json"],
                          headers={"Authorization": "Bearer sk-acme", "x-request-id": rid})
    assert r.headers["x-request-id"] == rid
    r = await client.post("/v1/chat/completions", json=_chat("sk-acme")["json"],
                          headers={"Authorization": "Bearer sk-acme", "x-request-id": "bad id; drop"})
    assert r.headers["x-request-id"] != "bad id; drop" and len(r.headers["x-request-id"]) == 32


@pytest.mark.parametrize("model", ["strong", "medium", "assistant:baska", "assistant:document-assistant",
                                   "assistant:draft"])
async def test_embed_key_calls_only_its_assistant(client, litellm, model):
    r = await client.post("/v1/chat/completions", **_chat("sk-gomme", model=model))
    assert (r.status_code, r.json()["error"]["code"]) == (403, "model_not_allowed")
    assert not litellm.keys_used_for("/v1/chat/completions")                       # modele hiç gitmedi


async def test_embed_key_without_assistant_is_invalid(client):
    r = await client.post("/v1/chat/completions", **_chat("sk-gomme-bozuk", model="assistant:ik"))
    assert (r.status_code, r.json()["error"]["code"]) == (401, "invalid_api_key")


async def test_gateway_down():
    app = _app(FakeLiteLLM(down=True))
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://agent") as c,
    ):
        r = await c.post("/v1/chat/completions", **_chat("sk-acme"))
    assert r.status_code == 502
    assert r.json()["error"]["code"] == "gateway_unavailable"


async def test_unknown_assistant_is_404_and_never_reaches_model(client, litellm):
    r = await client.post("/v1/chat/completions", **_chat("sk-acme", model="assistant:contract-review"))
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "assistant_not_found"
    assert litellm.keys_used_for("/v1/chat/completions") == set()


async def test_caller_key_not_in_repr():
    from modules.harness.domain.caller import CallerKey

    assert "sk-acme" not in repr(CallerKey(key="sk-acme", tenant_id=uuid.UUID(ACME), alias="a"))


def test_agent_service_has_no_service_key():
    """Yapısal koruma: agent-service master key'i veya kendi anahtarını hiç okumaz."""
    src = Path(__file__).resolve().parents[3] / "apps" / "agent_service"
    for f in src.rglob("*.py"):
        text = f.read_text().lower()
        assert "master_key" not in text, f
        assert "litellm_api_key" not in text, f


async def test_output_cap_exceeded(client, litellm):
    r = await client.post("/v1/chat/completions", **_chat("sk-acme", max_tokens=8001))
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "request_token_limit_exceeded"
    assert litellm.keys_used_for("/v1/chat/completions") == set()


async def test_inactive_tenant_key_rejected(client, litellm):
    """0.3'te açık kalan konu: askıdaki kiracının anahtarı model çağrısına ulaşmaz."""
    GUARD.inactive.add(uuid.UUID(ACME))
    try:
        r = await client.post("/v1/chat/completions", **_chat("sk-acme"))
    finally:
        GUARD.inactive.clear()
    assert (r.status_code, r.json()["error"]["code"]) == (403, "tenant_not_active")
    assert litellm.keys_used_for("/v1/chat/completions") == set()


async def test_health(client):
    r = await client.get("/health")
    assert r.json() == {"status": "ok"}


def _real_vllm_catalog() -> dict:
    return tomllib.loads((INFRA_DIR / "models.toml").read_text(encoding="utf-8"))


def _strong_model() -> str:
    """Gerçek kataloğun açık sohbet modeli: anahtar sabit yazılmaz, `strong` rolünden okunur (Q4)."""
    return _real_vllm_catalog()["vllm"]["roles"]["strong"]


def _lifecycle_catalog():
    """Gerçek models.toml (vllm) + beklemedeki ve emekli bloklar (MY K3); `.env`'e yaslanmaz."""
    raw = _real_vllm_catalog()
    models, strong, retired_on = raw["vllm"]["models"], raw["vllm"]["roles"]["strong"], date(2027, 1, 15)
    models["yedek-27b"] = deepcopy(models[strong]) | {"port": 8099, "state": "standby"}
    models["eski-14b"] = {"state": "retired", "kind": "chat", "customer": True, "replacement": strong,
                          "retired_on": retired_on}
    models["eski-guard"] = {"state": "retired", "kind": "chat", "customer": False, "retired_on": retired_on}
    return parse(raw, "vllm")


@pytest.fixture
async def lifecycle_client(litellm):
    app = _app(litellm)
    app.dependency_overrides[get_model_catalog] = _lifecycle_catalog
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://agent") as c,
    ):
        yield c


@pytest.mark.parametrize("stream", [False, True])
async def test_retired_customer_model_is_410_with_replacement(lifecycle_client, litellm, stream):
    """Dış sözleşme (MY K3, ADR-099 ek 1): emekli müşteri modeli 410 `model_retired`, yerine geçen ad
    `details[0].issue`'da; geçide model çağrısı yok (yalnızca anahtar doğrulaması)."""
    r = await lifecycle_client.post("/v1/chat/completions", **_chat("sk-acme", model="hisar-eski-14b", stream=stream))
    assert r.status_code == 410
    err = r.json()["error"]
    assert set(err) == {"code", "message", "details", "request_id"}
    assert err["code"] == "model_retired"
    assert err["details"][0] == {"field": "model", "issue": f"hisar-{_strong_model()}"}
    assert err["request_id"] == r.headers["x-request-id"]
    assert litellm.calls == [("/key/info", "sk-acme")]


@pytest.mark.parametrize("stream", [False, True])
async def test_standby_customer_model_is_503_disabled(lifecycle_client, litellm, stream):
    r = await lifecycle_client.post("/v1/chat/completions", **_chat("sk-acme", model="hisar-yedek-27b", stream=stream))
    assert r.status_code == 503
    err = r.json()["error"]
    assert err["code"] == "model_disabled" and err["request_id"] == r.headers["x-request-id"]
    assert litellm.calls == [("/key/info", "sk-acme")]


@pytest.mark.parametrize("stream", [False, True])
async def test_retired_internal_model_takes_todays_path(lifecycle_client, litellm, stream):
    """`customer = false` emekli ad bugünkü yoldan geçide gider (iç modelin durumu açığa çıkmaz)."""
    r = await lifecycle_client.post("/v1/chat/completions",
                                    **_chat("sk-acme", model="hisar-eski-guard", stream=stream))
    assert (r.status_code, r.json()["error"]["code"]) == (400, "gateway_rejected")
    assert litellm.calls == [("/key/info", "sk-acme"), ("/v1/chat/completions", "sk-acme")]
