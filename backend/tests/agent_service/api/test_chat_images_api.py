"""Dış sözleşme (GR, K5; public-api koşul 3, 7; docs/03 › agent-service): `/v1/chat/completions` resim kabul eder —
düz model yolu ve asistan yolu aynı kural. Gerçek uygulama (dış uç, kimlik, `ChatService`, `AgentRunner`, temizleyici,
katalog `vllm` / `ollama`), sahte LiteLLM ve sahte kısıtlar. Denetim sırası: kimlik → 413 → biçim 422 → kurum 403 →
model 422 → sayı / bayt / temizleme 422; akışlı istekte hata akış başlamadan HTTP durumu ve JSON zarfı. Hata gövdesinde
ve logda girdi (adres, base64) yok. Agent Protocol, gömme, telefon anahtarı: dizi içerik 422 (yalnızca metin).

agent-service'in kararı geçide (koruma servisi) bağlı değildir: korumayı kapatan kurumda ve koruma servisi düşmüşken de
aynı (geçit ek katman, tests/modules/guard/test_guard_service_images.py)."""
import base64
import io
import json
import logging
from http import HTTPStatus

import httpx
import pytest
from fastapi import Depends, Request
from PIL import Image

from apps.agent_service.config import get_agent_settings
from apps.agent_service.dependencies import get_agent_runner, get_model_catalog, get_model_gateway, get_tenant_limits
from apps.agent_service.wiring.infra import model_vision
from hisar_core.limits import Limit
from modules.harness.ports import ModelGateway, StoredAssistant
from modules.harness.services.agent_runner import AgentRunner, ConcurrencyGate
from modules.harness.services.image_input import ImageInput
from modules.inference.adapters.toml_catalog import catalog
from modules.platform.contract import PHONE_PURPOSE
from modules.studio.contract import Definition
from tests.modules.harness.test_agent_runner import Library, Limits, Search, Store
from tests.modules.harness.test_image_input import BusyCleaner

from .test_chat_api import ACME, KEYS, TEAM, FakeLiteLLM, _app, _Bytes

PHONE = {"key_alias": "acme/telefon", "team_id": TEAM, "metadata": {
    "tenant_id": ACME, "purpose": PHONE_PURPOSE, "phone": {"assistant": "ik"}, "user": "phone:hat-1"}}
MAX_BYTES = 200_000
ANSWER = {"choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": "Kırmızı."}}],
          "usage": {"prompt_tokens": 5, "completion_tokens": 2, "total_tokens": 7}}
SSE = b'data: {"choices":[{"delta":{"content":"K\xc4\xb1rm\xc4\xb1z\xc4\xb1."}}]}\n\ndata: [DONE]\n\n'


def png(fmt="PNG") -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (32, 16), (200, 0, 0)).save(out, fmt)
    return out.getvalue()


PNG_B64 = base64.b64encode(png()).decode()


def image(url=f"data:image/png;base64,{PNG_B64}", **extra) -> dict:
    return {"type": "image_url", "image_url": {"url": url, **extra}}


class ImageLiteLLM(FakeLiteLLM):
    """Anahtar doğrulaması üst sınıftan (telefon anahtarı eklendi); sohbet her model adına cevap verir, gövde
    kaydedilir."""

    def __init__(self) -> None:
        super().__init__()
        self.bodies: list[dict] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        key = request.headers.get("authorization", "").removeprefix("Bearer ")
        if key == "sk-telefon" and request.url.path == "/key/info":
            return httpx.Response(200, json={"key": "hash", "info": PHONE})
        if request.url.path != "/v1/chat/completions" or key not in KEYS:
            return super().__call__(request)
        self.calls.append((request.url.path, key))
        sent = json.loads(request.content)
        self.bodies.append(sent)
        if sent.get("stream"):
            return httpx.Response(200, stream=_Bytes(SSE), headers={"content-type": "text/event-stream"})
        return httpx.Response(200, json=ANSWER)


class ApiLimits(Limits):
    """Koşucunun sahte kısıtları + kurum anahtarı ve resim baytı; `broken`: kurum anahtarı okunamıyor."""

    def __init__(self) -> None:
        super().__init__(image_input_allowed=1, chat_attachment_max_bytes=MAX_BYTES)
        self.broken = False

    async def get(self, tenant_id, limit):
        if self.broken and limit == Limit.IMAGE_INPUT_ALLOWED:
            raise ConnectionError("veritabanı yok")
        return await super().get(tenant_id, limit)


@pytest.fixture(params=["vllm"])
async def api(request, monkeypatch):
    """`vllm`: görme tablolu katalog (Qwen4); `ollama`: tablosuz katalog (görmesiz model). Asistan `ik` güçlü rolle."""
    monkeypatch.setenv("MODEL_BACKEND", request.param)
    get_agent_settings.cache_clear()
    s, litellm, limits = get_agent_settings(), ImageLiteLLM(), ApiLimits()
    models_toml = catalog(s.models_file, s.model_backend)
    app = _app(litellm)

    def runner(req: Request, models: ModelGateway = Depends(get_model_gateway)) -> AgentRunner:
        """Ürünün geçidi, katalog bağlaması (`model_vision`) ve temizleyicisi; veritabanı portları sahte."""
        definition = Definition("strong", "Sen görsel yardım asistanısın.", (), 0.1)
        return AgentRunner(models, limits, Search(), Library(), ConcurrencyGate(),
                           Store(StoredAssistant("ik", "Görsel", definition, ())), model_name=models_toml.name,
                           model_context=lambda role: 32768, model_vision=model_vision(s),
                           images=ImageInput(limits, req.app.state.image_cleaner))
    app.dependency_overrides[get_agent_runner] = runner
    app.dependency_overrides[get_tenant_limits] = lambda: limits
    app.dependency_overrides[get_model_catalog] = lambda: models_toml
    try:
        async with app.router.lifespan_context(app), httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app, raise_app_exceptions=False), base_url="http://agent") as client:
            yield client, litellm, limits, models_toml.name("strong")
    finally:
        get_agent_settings.cache_clear()


PATHS = ["model", "assistant"]


async def post(api, path, *parts, key="sk-acme", stream=False, role="user", **extra):
    client, _, _, model = api
    body = {"model": model if path == "model" else "assistant:ik", "stream": stream,
            "messages": [{"role": role, "content": list(parts)}], **extra}
    return await client.post("/v1/chat/completions", headers={"Authorization": f"Bearer {key}"}, json=body)


def error(r: httpx.Response) -> tuple[int, str]:
    assert r.headers["content-type"].startswith("application/json")           # akışlı istekte de zarf
    err = r.json()["error"]
    assert err["request_id"] == r.headers.get("x-request-id", "")             # 413 istek kimliği katmanından önce
    assert PNG_B64[:24] not in r.text and "data:" not in r.text                 # girdi yansıtılmaz
    return r.status_code, err["code"]


# --- kabul edilen istek ---------------------------------------------------------------------------------------
@pytest.mark.parametrize("stream", [False, True])
async def test_model_path_accepts_text_and_image_and_sends_clean_webp(api, stream):
    r = await post(api, "model", {"type": "text", "text": "Bu ne renk?"}, image(detail="low"), stream=stream)
    assert r.status_code == HTTPStatus.OK and "Kırmızı." in r.text
    sent = api[1].bodies[0]["messages"][0]["content"]
    assert sent[0] == {"type": "text", "text": "Bu ne renk?"}
    assert sent[1]["image_url"]["url"].startswith("data:image/webp;base64,") and "detail" not in sent[1]["image_url"]


async def test_assistant_path_accepts_text_and_image(api):
    r = await post(api, "assistant", {"type": "text", "text": "Bu ne renk?"}, image())
    assert r.status_code == HTTPStatus.OK and r.json()["choices"][0]["message"]["content"] == "Kırmızı."
    text, sent = api[1].bodies[0]["messages"][-1]["content"]       # ana çağrıda yer tutucu + temizlenmiş resim
    assert text == {"type": "text", "text": "Bu ne renk?\n[resim 1]"}
    assert sent["image_url"]["url"].startswith("data:image/webp;base64,") and "detail" not in sent["image_url"]


@pytest.mark.parametrize("path", PATHS)
async def test_text_only_parts_are_read_as_before(api, path):
    r = await post(api, path, {"type": "text", "text": "Merhaba"})
    assert r.status_code == HTTPStatus.OK
    assert "data:image" not in json.dumps(api[1].bodies)


# --- kurum anahtarı (arızada kapalı) ----------------------------------------------------------------------------
@pytest.mark.parametrize("stream", [False, True])
@pytest.mark.parametrize("path", PATHS)
async def test_image_only_request_with_tenant_switch_off_is_403_and_never_reaches_model(api, path, stream):
    api[2].values[Limit.IMAGE_INPUT_ALLOWED] = 0
    r = await post(api, path, image(), stream=stream)                          # resim-tek istek (metinsiz)
    assert error(r) == (403, "image_input_not_allowed")
    assert api[1].bodies == []


@pytest.mark.parametrize("path", PATHS)
async def test_unreadable_tenant_switch_fails_closed(api, path):
    api[2].broken = True
    r = await post(api, path, image())
    assert r.status_code == HTTPStatus.INTERNAL_SERVER_ERROR and api[1].bodies == []


# --- biçim ------------------------------------------------------------------------------------------------------
BAD = [
    ((image("http://ornek.com/a.png"),), "user", "address"),
    ((image("https://ornek.com/a.png"),), "user", "address"),
    ((image("file:///etc/passwd"),), "user", "address"),
    ((image("data:text/html;base64,PGI+"),), "user", "address"),
    ((image("data:image/svg+xml;base64,PHN2Zz4="),), "user", "address"),
    ((image("data:image/gif;base64,R0lGODlh"),), "user", "address"),
    ((image(),), "system", "role"),
    ((image(),), "assistant", "role"),
    ((image(),), "tool", "role"),
    (({"type": "input_audio", "input_audio": {"data": "AA==", "format": "wav"}},), "user", "part_type"),
    (({"type": "file", "file": {"file_data": "AA=="}},), "user", "part_type"),
    (({"type": "video_url", "video_url": {"url": "data:video/mp4;base64,AA=="}},), "user", "part_type"),
    (({"type": "image_url", "image_url": f"data:image/png;base64,{PNG_B64}"},), "user", "image_url"),
    ((image("data:image/png;base64,***"),), "user", "base64"),
]


@pytest.mark.parametrize(("parts", "role", "issue"), BAD)
@pytest.mark.parametrize("path", PATHS)
async def test_invalid_parts_are_422_without_echo(api, path, parts, role, issue):
    r = await post(api, path, *parts, role=role)
    assert error(r) == (422, "validation_error")
    assert r.json()["error"]["details"] == [{"field": "messages.0.content.0", "issue": issue}]
    assert api[1].bodies == []


@pytest.mark.parametrize("path", PATHS)
async def test_format_is_checked_before_the_tenant_switch(api, path):
    api[2].values[Limit.IMAGE_INPUT_ALLOWED] = 0
    assert error(await post(api, path, image("http://ornek.com/a.png"))) == (422, "validation_error")


# --- sayı, bayt, temizleme -------------------------------------------------------------------------------------
@pytest.mark.parametrize("path", PATHS)
async def test_count_bytes_and_unreadable_image_are_422(api, path):
    r = await post(api, path, *[image()] * 5)                                     # max_images (4) + 1
    assert error(r) == (422, "validation_error") and r.json()["error"]["details"][0]["issue"] == "count"
    api[2].values[Limit.CHAT_ATTACHMENT_MAX_BYTES] = len(png()) - 1               # resim baytı sınır + 1
    r = await post(api, path, image())
    assert error(r) == (422, "validation_error") and r.json()["error"]["details"][0]["issue"] == "size"
    api[2].values[Limit.CHAT_ATTACHMENT_MAX_BYTES] = MAX_BYTES
    jpeg = base64.b64encode(png("JPEG")).decode()                                 # imza ≠ MIME
    r = await post(api, path, image(f"data:image/png;base64,{jpeg}"))
    assert error(r) == (422, "validation_error") and r.json()["error"]["details"][0]["issue"] == "unreadable"
    assert api[1].bodies == []


@pytest.mark.parametrize("stream", [False, True])
@pytest.mark.parametrize("path", PATHS)
async def test_busy_cleaner_is_429_before_the_stream_and_never_reaches_model(api, path, stream):
    api[0]._transport.app.state.image_cleaner = BusyCleaner(concurrency=1, timeout_s=1)  # type: ignore[attr-defined]
    r = await post(api, path, {"type": "text", "text": "Bu ne renk?"}, image(), stream=stream)
    assert error(r) == (429, "rate_limited")
    assert api[1].bodies == []


async def test_body_over_10_mib_is_413_before_anything_else(api):
    big = "A" * (10 * 1024 * 1024)
    r = await post(api, "model", image(f"data:image/png;base64,{big}"))
    assert error(r) == (413, "payload_too_large") and api[1].bodies == []


async def test_processor_fields_are_422_on_the_model_path(api):
    r = await post(api, "model", {"type": "text", "text": "x"}, mm_processor_kwargs={"max_pixels": 99_999_999})
    assert error(r) == (422, "validation_error")
    assert r.json()["error"]["details"] == [{"field": "mm_processor_kwargs", "issue": "not_supported"}]


# --- görmesiz model (tablosuz katalog) ---------------------------------------------------------------------------
@pytest.mark.parametrize("api", ["ollama"], indirect=True)
@pytest.mark.parametrize("stream", [False, True])
@pytest.mark.parametrize("path", PATHS)
async def test_model_without_vision_is_422_unsupported(api, path, stream):
    r = await post(api, path, {"type": "text", "text": "Bu ne?"}, image(), stream=stream)
    assert error(r) == (422, "image_input_unsupported")
    assert r.json()["error"]["message"] == "Seçilen model resim girdisi kabul etmiyor"
    assert api[1].bodies == []


@pytest.mark.parametrize("api", ["ollama"], indirect=True)
@pytest.mark.parametrize("stream", [False, True])
@pytest.mark.parametrize("path", PATHS)
async def test_tenant_switch_is_checked_before_model_vision(api, path, stream):
    """Görmesiz model + kurum kapalı: 403 `image_input_not_allowed`, 422 `image_input_unsupported` değil."""
    api[2].values[Limit.IMAGE_INPUT_ALLOWED] = 0
    r = await post(api, path, {"type": "text", "text": "Bu ne?"}, image(), stream=stream)
    assert error(r) == (403, "image_input_not_allowed")
    assert api[1].bodies == []


# --- API dışı çağıranlar ve uçlar ---------------------------------------------------------------------------------
@pytest.mark.parametrize("key", ["sk-gomme", "sk-telefon"])
async def test_embed_and_phone_keys_accept_only_text_content(api, key):
    r = await post(api, "assistant", {"type": "text", "text": "Merhaba"}, key=key)
    assert error(r) == (422, "validation_error")
    assert r.json()["error"]["details"] == [{"field": "messages.0.content", "issue": "parts_not_allowed"}]
    assert api[1].bodies == []


async def test_stateless_agent_protocol_run_accepts_only_text_content(api):
    client = api[0]
    r = await client.post("/runs/wait", headers={"Authorization": "Bearer sk-gomme"}, json={
        "assistant_id": "assistant:ik", "input": {"messages": [{"role": "user", "content": [image()]}]}})
    assert error(r) == (422, "validation_error") and api[1].bodies == []


# --- log ---------------------------------------------------------------------------------------------------------
async def test_logs_carry_no_image_address_or_bytes(api, caplog):
    caplog.set_level(logging.DEBUG)
    await post(api, "model", {"type": "text", "text": "Bu ne?"}, image())
    await post(api, "assistant", image())
    await post(api, "model", image("http://ornek.com/a.png"))
    api[2].values[Limit.IMAGE_INPUT_ALLOWED] = 0
    await post(api, "model", image())
    assert caplog.records
    assert "data:" not in caplog.text and PNG_B64[:24] not in caplog.text and "ornek.com" not in caplog.text
