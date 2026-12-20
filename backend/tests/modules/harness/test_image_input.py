"""Resim girdisi (GR, K5; docs/07 › Resim girdisi): biçim kuralı, kurum anahtarı (arızada kapalı), model yeteneği,
sayı / bayt / temizleme, düz model yolu (bütçe, işleyici alanları), asistan yolu (rol, yer tutucu) ve `adopt` kaydı.
HTTP ve LiteLLM yok; dış sözleşme tests/agent_service/api/test_chat_images_api.py'de."""
import base64
import io
import uuid
from dataclasses import replace

import pytest
from PIL import Image

from hisar_core.errors import AppError
from hisar_core.images import BoundedImageCleaner, ImageBusyError
from hisar_core.limits import Limit
from modules.harness.domain.agent import conversation
from modules.harness.domain.caller import CallerKey
from modules.harness.domain.image_input import request_images
from modules.harness.ports import StoredAssistant
from modules.harness.services.agent_runner import AgentRunner, ConcurrencyGate
from modules.harness.services.chat_service import ChatService
from modules.harness.services.image_input import ImageInput
from modules.inference.contract import VisionSpec
from modules.platform.contract import PHONE_PURPOSE
from modules.studio.contract import Definition
from tests.agent_service.fakes import FakeTenantLimits
from tests.modules.harness.test_agent_runner import Library, Limits, ScriptedModel, Search, Store, answer
from tests.modules.harness.test_chat_service import FakeModelGateway
from tests.modules.harness.test_runs import Store as RunStore
from tests.modules.harness.test_runs import service

VISION = VisionSpec(max_images=2, max_side=64, image_tokens=4098)
API = CallerKey(key="sk-app", tenant_id=uuid.uuid4(), alias="acme/app", team_id="t")
MAX_BYTES = 50_000


def png(size=(16, 8), fmt="PNG") -> bytes:
    out = io.BytesIO()
    Image.new("RGB", size, (200, 0, 0)).save(out, fmt)
    return out.getvalue()


def data_url(data: bytes, kind="png") -> str:
    return f"data:image/{kind};base64," + base64.b64encode(data).decode()


def image_part(url: str, **extra) -> dict:
    return {"type": "image_url", "image_url": {"url": url, **extra}}


def ask(*parts, role="user", model="hisar-gorur") -> dict:
    return {"model": model, "messages": [{"role": role, "content": list(parts)}]}


def one_image(**extra) -> dict:
    return ask({"type": "text", "text": "Bu ne renk?"}, image_part(data_url(png()), **extra))


class ImageLimits(FakeTenantLimits):
    """Kurum anahtarı ve resim baytı sınırıyla; `broken`: kurum anahtarı okunamıyor (veritabanı yok)."""

    def __init__(self, allowed=1, max_bytes=MAX_BYTES, *, broken=False):
        super().__init__()
        self.values = {Limit.IMAGE_INPUT_ALLOWED: allowed, Limit.CHAT_ATTACHMENT_MAX_BYTES: max_bytes,
                       Limit.REQUEST_OUTPUT_TOKENS: 100}
        self.broken, self.asked = broken, []

    async def get(self, tenant_id, limit):
        self.asked.append(limit)
        if self.broken and limit == Limit.IMAGE_INPUT_ALLOWED:
            raise ConnectionError("veritabanı yok")
        return self.values[limit] if limit in self.values else await super().get(tenant_id, limit)


def cleaner(concurrency=2):
    return BoundedImageCleaner(concurrency=concurrency, timeout_s=10)


def issue(exc: pytest.ExceptionInfo[AppError]) -> tuple[str, int, str]:
    return exc.value.code, exc.value.status, exc.value.details[0]["issue"] if exc.value.details else ""


# --- biçim (domain) --------------------------------------------------------------------------------------------
@pytest.mark.parametrize("url", ["http://ornek.com/a.png", "https://ornek.com/a.png", "file:///etc/passwd",
                                 "data:text/html;base64,PGI+", "data:image/svg+xml;base64,PHN2Zz4=",
                                 "data:image/gif;base64,R0lGODlh", "data:image/jpg;base64,/9j/",
                                 " data:image/png;base64,"])
def test_only_strict_data_image_address(url):
    with pytest.raises(AppError) as exc:
        request_images(ask(image_part(url))["messages"], parts_allowed=True)
    assert issue(exc) == ("validation_error", 422, "address")
    assert url not in str(exc.value.details) and exc.value.details[0]["field"] == "messages.0.content.0"


@pytest.mark.parametrize("role", ["system", "assistant", "tool", "developer"])
def test_image_only_in_user_role(role):
    with pytest.raises(AppError) as exc:
        request_images(ask(image_part(data_url(png())), role=role)["messages"], parts_allowed=True)
    assert issue(exc) == ("validation_error", 422, "role")


@pytest.mark.parametrize("part", [{"type": "input_audio", "input_audio": {"data": "AA==", "format": "wav"}},
                                  {"type": "file", "file": {"file_data": "AA=="}},
                                  {"type": "video_url", "video_url": {"url": "data:video/mp4;base64,AA=="}},
                                  {"type": "refusal", "refusal": "hayır"}, {"text": "türsüz"}, "düz dize"])
def test_only_text_and_image_parts(part):
    with pytest.raises(AppError) as exc:
        request_images(ask(part)["messages"], parts_allowed=True)
    assert issue(exc) == ("validation_error", 422, "part_type")


@pytest.mark.parametrize(("part", "expected"), [
    ({"type": "image_url", "image_url": data_url(png())}, "image_url"),          # dize biçimi: yalnızca nesne
    ({"type": "image_url", "image_url": {"detail": "high"}}, "image_url"),
    (image_part("data:image/png;base64,iVBOR w0K"), "base64"),                     # boşluk: validate=True
    ({"type": "text", "text": 5}, "text"),
])
def test_image_url_object_and_base64(part, expected):
    with pytest.raises(AppError) as exc:
        request_images(ask(part)["messages"], parts_allowed=True)
    assert issue(exc) == ("validation_error", 422, expected)


def test_parts_not_allowed_outside_api_and_text_only_list_is_fine():
    text_only = ask({"type": "text", "text": "Merhaba"}, {"type": "text", "text": "nasılsın"})
    assert request_images(text_only["messages"], parts_allowed=True) == []
    for body in (text_only, one_image()):
        with pytest.raises(AppError) as exc:
            request_images(body["messages"], parts_allowed=False)
        assert issue(exc) == ("validation_error", 422, "parts_not_allowed")
    assert request_images([{"role": "user", "content": "dize"}], parts_allowed=False) == []


def test_conversation_reads_text_parts_and_names_images_without_bytes():
    messages = [{"role": "user", "content": [{"type": "text", "text": "İki resim"}, image_part(data_url(png())),
                                             image_part(data_url(png()))]},
                {"role": "assistant", "content": [{"type": "text", "text": "Gördüm."}]},
                {"role": "user", "content": [image_part(data_url(png()))]},
                {"role": "system", "content": "ezilmez"}]
    assert conversation(messages) == [{"role": "user", "content": "İki resim\n[resim 1]\n[resim 2]"},
                                      {"role": "assistant", "content": "Gördüm."},
                                      {"role": "user", "content": "[resim 3]"}]


# --- kurum anahtarı ve model (service) ---------------------------------------------------------------------------
async def test_screen_tenant_switch_off_is_403_and_text_request_does_not_read_it():
    limits = ImageLimits(allowed=0)
    with pytest.raises(AppError) as exc:
        await ImageInput(limits, cleaner()).screen(API, ask(image_part(data_url(png()))), parts_allowed=True)
    assert (exc.value.code, exc.value.status) == ("image_input_not_allowed", 403)
    limits.asked.clear()
    await ImageInput(limits, cleaner()).screen(API, ask({"type": "text", "text": "x"}), parts_allowed=True)
    assert limits.asked == []                                     # resimsiz istekte kısıt okunmaz


async def test_screen_fails_closed_when_switch_cannot_be_read():
    with pytest.raises(ConnectionError):
        await ImageInput(ImageLimits(broken=True), cleaner()).screen(API, one_image(), parts_allowed=True)


async def test_admit_order_model_then_count_then_bytes():
    images = ImageInput(ImageLimits(max_bytes=10), cleaner())
    three = ask(*[image_part(data_url(png()))] * 3)
    with pytest.raises(AppError) as exc:
        await images.admit(API, three, None)                       # görmesiz model önce
    assert (exc.value.code, exc.value.status) == ("image_input_unsupported", 422)
    with pytest.raises(AppError) as exc:
        await images.admit(API, three, VISION)                     # max_images + 1
    assert issue(exc) == ("validation_error", 422, "count")
    with pytest.raises(AppError) as exc:
        await images.admit(API, one_image(), VISION)               # resim baytı sınır + 1
    assert issue(exc) == ("validation_error", 422, "size") and exc.value.details[0]["field"] == "messages.0.content.1"
    with pytest.raises(AppError) as exc:
        await ImageInput(ImageLimits()).admit(API, one_image(), VISION)       # temizleyici yoksa resim yok
    assert exc.value.code == "image_input_unsupported"


@pytest.mark.parametrize("url", [data_url(png(fmt="JPEG")),                                # imza ≠ MIME (png)
                                 data_url(b"\x89PNG\r\n\x1a\nbozuk"),                     # bozuk resim
                                 data_url(png(fmt="PNG"), "webp"),
                                 "data:image/png;base64,"])                                # boş
async def test_unreadable_image_is_422_without_pillow_text(url):
    with pytest.raises(AppError) as exc:
        await ImageInput(ImageLimits(), cleaner()).admit(API, ask(image_part(url)), VISION)
    assert issue(exc) == ("validation_error", 422, "unreadable") and exc.value.message == "İleti içeriği geçersiz"


async def test_decompression_bomb_is_422():
    out = io.BytesIO()
    Image.new("1", (6000, 6000)).save(out, "PNG")                                  # 36 MP > piksel tavanı
    with pytest.raises(AppError) as exc:
        await ImageInput(ImageLimits(max_bytes=10_000_000), cleaner()).admit(
            API, ask(image_part(data_url(out.getvalue()))), VISION)
    assert issue(exc) == ("validation_error", 422, "unreadable")


class BusyCleaner(BoundedImageCleaner):
    """Süreçteki eşzamanlı çözme sınırı dolu (gerçek davranışı tests/core'da)."""

    async def clean(self, data, rule):
        raise ImageBusyError


async def test_busy_cleaner_is_429():
    with pytest.raises(AppError) as exc:
        await ImageInput(ImageLimits(), BusyCleaner(concurrency=1, timeout_s=1)).admit(API, one_image(), VISION)
    assert (exc.value.code, exc.value.status) == ("rate_limited", 429)


async def test_admitted_image_is_replaced_with_clean_webp_and_detail_dropped():
    body = one_image(detail="high")
    out = await ImageInput(ImageLimits(), cleaner()).admit(API, body, VISION)
    part = out["messages"][0]["content"][1]
    assert set(part) == {"type", "image_url"} and set(part["image_url"]) == {"url"}
    url = part["image_url"]["url"]
    assert url.startswith("data:image/webp;base64,")
    with Image.open(io.BytesIO(base64.b64decode(url.split(",", 1)[1]))) as img:
        assert img.format == "WEBP" and max(img.size) <= VISION.max_side and not img.info.get("exif")
    assert body["messages"][0]["content"][1]["image_url"]["url"].startswith("data:image/png")   # girdi değişmedi
    assert out["messages"][0]["content"][0] == {"type": "text", "text": "Bu ne renk?"}


# --- düz model yolu (ChatService) -----------------------------------------------------------------------------
def chat(models, limits=None, vision=VISION):
    limits = limits or ImageLimits()
    return ChatService(models, limits, lambda name: 1_000_000, vision_of=lambda name: vision if name == "hisar-gorur"
                       else None, images=ImageInput(limits, cleaner()))


async def test_passthrough_sends_cleaned_image_to_model():
    models = FakeModelGateway()
    await chat(models).run(API, one_image())
    sent = models.calls[0][2]["messages"][0]["content"][1]["image_url"]["url"]
    assert sent.startswith("data:image/webp;base64,")


async def no_run(caller, body, *, protocol="openai"):
    raise AssertionError("koşu başlamamalı")


@pytest.mark.parametrize("case", ["switch_off", "unreadable_switch", "agent_protocol", "embed", "phone", "portal"])
async def test_image_only_request_never_reaches_model(case):
    """Kırmızı örnekler: resim-tek istek (metinsiz) — kurum kapalı, kurum anahtarı okunamıyor, API dışı çağıran."""
    models, body = FakeModelGateway(), ask(image_part(data_url(png())))
    limits = ImageLimits(allowed=0 if case == "switch_off" else 1, broken=case == "unreadable_switch")
    caller = {"embed": replace(API, purpose="embed", embed_assistant="ik"), "phone": replace(
        API, purpose=PHONE_PURPOSE, phone_assistant="ik"), "portal": replace(API, purpose="portal-chat")}.get(case, API)
    if case in ("embed", "phone"):
        body["model"] = "assistant:ik"
    service = chat(models, limits)
    service.register_prefix("assistant:", no_run)
    with pytest.raises((AppError, ConnectionError)) as exc:
        await service.run(caller, body, protocol="agent" if case == "agent_protocol" else "openai")
    expected = {"switch_off": ("image_input_not_allowed", 403), "unreadable_switch": None}.get(
        case, ("validation_error", 422))
    if expected is not None:
        assert (exc.value.code, exc.value.status) == expected
    assert models.calls == []


async def test_passthrough_unsupported_model_and_processor_fields():
    models = FakeModelGateway()
    with pytest.raises(AppError) as exc:
        await chat(models).run(API, one_image() | {"model": "hisar-gormez"})
    assert (exc.value.code, exc.value.status) == ("image_input_unsupported", 422)
    for field in ("mm_processor_kwargs", "media_io_kwargs", "chat_template", "chat_template_kwargs", "vllm_xargs",
                  "extra_body"):
        with pytest.raises(AppError) as exc:
            await chat(models).run(API, {"model": "hisar-gorur", "messages": [{"role": "user", "content": "x"}],
                                         field: {"max_pixels": 99999999}})
        assert exc.value.details == [{"field": field, "issue": "not_supported"}]
    assert models.calls == []


async def test_passthrough_budget_counts_catalog_image_tokens_not_85():
    models, limits = FakeModelGateway(), ImageLimits()
    service = ChatService(models, limits, lambda name: 3000, vision_of=lambda name: VISION,
                          images=ImageInput(limits, cleaner()))
    with pytest.raises(AppError) as exc:                           # 85 sayılsaydı sığardı; 4098 sığmaz
        await service.run(API, one_image())
    assert exc.value.code == "context_too_long" and models.calls == []


# --- asistan yolu (AgentRunner) ---------------------------------------------------------------------------------
def runner(model, vision_of, limits=None):
    limits = limits or Limits(**{Limit.CHAT_ATTACHMENT_MAX_BYTES.value: MAX_BYTES})
    definition = Definition("medium", "Sen İK asistanısın.", (), 0.1)
    return AgentRunner(model, limits, Search(), Library(), ConcurrencyGate(),
                       Store(StoredAssistant("ik", "İK", definition, ())), model_context=lambda role: 16384,
                       model_vision=vision_of, images=ImageInput(limits, cleaner()))


async def test_assistant_path_checks_the_resolved_role_and_main_call_gets_the_clean_image():
    model = ScriptedModel(answer("Kırmızı."))
    with pytest.raises(AppError) as exc:                           # tanımın rolü medium; yalnızca strong görüyor
        await runner(model, lambda role: VISION if role == "strong" else None).handle(API, one_image() | {
            "model": "assistant:ik"})
    assert exc.value.code == "image_input_unsupported" and model.calls == []
    out = await runner(model, lambda role: VISION if role == "medium" else None).handle(API, one_image() | {
        "model": "assistant:ik"})
    assert out.body["choices"][0]["message"]["content"] == "Kırmızı."
    text, image = model.calls[0][1]["messages"][-1]["content"]             # bayt ana çağrıda ara katmanla (adım 11)
    assert text == {"type": "text", "text": "Bu ne renk?\n[resim 1]"}
    assert image["image_url"]["url"].startswith("data:image/webp;base64,")      # temizlenmiş resim, `detail` yok


async def test_assistant_path_unknown_assistant_is_404_before_image_check():
    with pytest.raises(AppError) as exc:
        await runner(ScriptedModel(), lambda role: None).handle(API, one_image() | {"model": "assistant:yok"})
    assert exc.value.code == "assistant_not_found"


# --- onaya düşen koşunun kaydı (`adopt`) ------------------------------------------------------------------------
async def test_adopted_run_input_keeps_text_and_image_name_without_bytes():
    store = RunStore()
    completion = {"choices": [{"message": {"role": "assistant", "content": "Onay bekliyor"}}], "metadata": {
        "pending_action": {"id": str(uuid.uuid4()), "tool": "createJiraIssue", "server": "jira", "args": {}}}}
    out = await service(None, store).adopt(API, one_image() | {"model": "assistant:jira"}, completion)
    run = store.rows[uuid.UUID(out["metadata"]["hisar"]["run_id"])]
    assert run.input == {"messages": [{"role": "user", "content": "Bu ne renk?\n[resim 1]"}]}
    assert "data:image" not in str(run.input) and "base64" not in str(run.input)
