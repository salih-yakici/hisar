"""Koşunun resmi (GR adım 11; docs/07 › Resim girdisi): portal resim eki (`metadata.attachments`, yalnızca portal sohbet
anahtarında), koşu başı denetim (kurum anahtarı, modelin görmesi, `max_images`), ara katman (bayt yalnızca ana model
çağrısında, durumda yer tutucu), bağlam bütçesi (`image_tokens × sayı`) ve OpenAI dönüşümü. Çağrı türleri, checkpoint
ve DBOS girdisi `test_image_calls.py`'de. Sahte portlar; HTTP ve LiteLLM yok."""
import base64
import logging
import uuid
from dataclasses import replace

import pytest
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

from hisar_core.errors import AppError
from modules.conversations.contract import image_key
from modules.harness.domain.assistant import NOT_FOUND_ANSWER
from modules.harness.domain.attachments import AttachedImage, read_attachments, read_images
from modules.harness.domain.run_images import IMAGES_HEADER, NOT_SENT, RunImage, RunImages, images_message
from modules.harness.ports import StoredAssistant
from modules.harness.services.agent_runner import AgentRunner, ConcurrencyGate
from modules.harness.services.gateway_model import to_openai
from modules.harness.services.image_input import ImageInput
from modules.harness.services.image_layer import with_image_parts
from modules.harness.services.retrieval_router import ROUTER_MAX_TOKENS
from modules.harness.services.write_gate import untrusted_seen
from modules.inference.contract import VisionSpec
from modules.studio.contract import Definition, Delegate
from tests.modules.harness.test_agent_runner import (
    CALLER,
    COL,
    TENANT,
    EmptySearch,
    Library,
    Limits,
    RunLog,
    ScriptedModel,
    Search,
    Store,
    answer,
    tool_call,
)
from tests.modules.harness.test_image_input import cleaner, data_url, image_part, png

VISION = VisionSpec(max_images=2, max_side=64, image_tokens=100)
PORTAL = replace(CALLER, purpose="portal-chat", user="u-ayse")
STORED = b"RIFF-sakli-webp-1"                       # depodaki temizlenmiş resim (portal yüklemede temizledi)


def key(n: int) -> str:
    return image_key(TENANT, "u-ayse", uuid.UUID(int=n))


def image_limits(allowed=1, **over):
    return Limits(image_input_allowed=allowed, chat_attachment_max_bytes=50_000, **over)


class Reader:
    """conversations `ImageReader` sahtesi: kurum + anahtar → bayt; `fail`: depoya ulaşılamıyor."""

    def __init__(self, stored=None, fail=False):
        self.stored, self.fail, self.asked = stored or {}, fail, []

    async def read(self, tenant_id, image_key):
        self.asked.append((tenant_id, image_key))
        if self.fail:
            raise AppError("storage_unavailable", 502, "Depolama hatası: baglanti")
        return self.stored.get(image_key)


def runner(model, *, limits=None, reader=None, vision=VISION, log=None, context=16384, search=None, store=None):
    limits = limits or image_limits()
    definition = Definition("strong", "Sen görsel yardım asistanısın.", (), 0.1)
    return AgentRunner(model, limits, search or Search(), Library(), ConcurrencyGate(),
                       store or Store(StoredAssistant("gorsel", "Görsel", definition, ())),
                       model_context=lambda role: context,
                       model_vision=lambda role: vision, images=ImageInput(limits, cleaner(), reader), run_log=log)


def item(name, n=None, current=True):
    return {"name": name, "image": True, "current": current, **({"image_key": key(n)} if n else {})}


def portal_body(*items, text="Bu ekranda ne yazıyor?"):
    return {"model": "assistant:gorsel", "messages": [{"role": "user", "content": text}],
            "metadata": {"attachments": list(items)}}


def api_body(*images, text="Bu ne renk?"):
    return {"model": "assistant:gorsel", "messages": [{"role": "user", "content": [
        {"type": "text", "text": text}, *(image_part(data_url(i)) for i in images)]}]}


def addresses(call_body: dict) -> list[str]:
    """Model çağrısındaki resim adresleri (parça dizisindeki `image_url`)."""
    return [p["image_url"]["url"] for m in call_body["messages"] if isinstance(m["content"], list)
            for p in m["content"] if p["type"] == "image_url"]


def webp(data: bytes) -> str:
    return "data:image/webp;base64," + base64.b64encode(data).decode()


# --- saf parçalar -----------------------------------------------------------------------------------------------
def test_parts_go_to_the_latest_message_with_the_placeholder_and_input_is_unchanged():
    messages = [HumanMessage("eski soru [resim 1]"), AIMessage("tamam"), HumanMessage("Şuna bak: [resim 1] [resim 2]")]
    images = RunImages((RunImage(1, data=b"a"), RunImage(2, data=b"b"), RunImage(3)), 100)
    out = with_image_parts(messages, images)
    assert out[0] is messages[0] and messages[2].content == "Şuna bak: [resim 1] [resim 2]"
    assert out[2].content == [{"type": "text", "text": "Şuna bak: [resim 1] [resim 2]"},
                              {"type": "image_url", "image_url": {"url": webp(b"a")}},
                              {"type": "image_url", "image_url": {"url": webp(b"b")}}]
    assert with_image_parts([HumanMessage("[resim 3] yer tutucu, bayt yok")], images)[0].content == \
        "[resim 3] yer tutucu, bayt yok"


def test_images_message_names_every_image_and_marks_the_unsent():
    images = RunImages((RunImage(1, "eski.png"), RunImage(2, "ekran.png", b"x")), 100)
    assert images_message(images) == f"{IMAGES_HEADER}\n[resim 1] eski.png ({NOT_SENT})\n[resim 2] ekran.png"
    assert images_message(RunImages((RunImage(1, data=b"x"),), 100)) is None      # API resmi iletisinde
    assert images.reserve() == 100                                                 # yalnızca gönderilen sayılır


def test_image_items_are_not_text_attachments_and_text_items_are_not_images():
    body = {"metadata": {"attachments": [{"name": "a.txt", "text": "metin"}, item("b.png", 2),
                                         {"name": "c.png", "image": True, "text": "sızma", "current": False}]}}
    assert [a.name for a in read_attachments(body)] == ["a.txt"]
    assert read_images(body) == [AttachedImage("b.png", True, key(2)), AttachedImage("c.png", False)]


def test_openai_body_keeps_image_parts_only_on_user_messages():
    parts = [{"type": "text", "text": "metin"}, {"type": "image_url", "image_url": {"url": webp(b"a")}}]
    assert to_openai(HumanMessage(parts), images=True) == {"role": "user", "content": parts}
    assert to_openai(HumanMessage(parts))["content"] == "metin"              # resim almayan model
    for message in (ToolMessage(parts, tool_call_id="c1"), AIMessage(parts), SystemMessage(parts)):
        assert to_openai(message, images=True)["content"] == "metin"                    # araç / MCP çıktısı resim olarak girmez
    assert to_openai(HumanMessage([{"type": "text", "text": "a"}, {"type": "text", "text": "b"}]))["content"] == "ab"


# --- API resmi (K5) ---------------------------------------------------------------------------------------------
async def test_api_image_reaches_the_main_call_next_to_its_placeholder():
    model = ScriptedModel(answer("Kırmızı."))
    await runner(model).handle(CALLER, api_body(png()))
    text, image = model.calls[0][1]["messages"][-1]["content"]
    assert text == {"type": "text", "text": "Bu ne renk?\n[resim 1]"}
    assert image["image_url"]["url"].startswith("data:image/webp;base64,")


async def test_api_key_metadata_attachments_are_ignored():
    """Security koşul 8: resim başvurusu yalnızca portal sohbetinde; API anahtarının `metadata.attachments`'ı yok
    sayılır (depoya sorulmaz, ileti ya da resim yok)."""
    model, reader = ScriptedModel(answer("Göremiyorum.")), Reader({key(1): STORED})
    await runner(model, reader=reader).handle(CALLER, portal_body(item("ekran.png", 1)))
    assert reader.asked == [] and addresses(model.calls[0][1]) == []
    assert IMAGES_HEADER not in str(model.calls[0][1]["messages"])


# --- portal resmi -----------------------------------------------------------------------------------------------
async def test_portal_image_is_read_with_the_tenant_and_sent_only_in_the_main_call():
    model, reader = ScriptedModel(answer("Hata kodu 42.")), Reader({key(1): STORED})
    out = await runner(model, reader=reader).handle(PORTAL, portal_body(item("ekran.png", 1)))
    assert out.body["choices"][0]["message"]["content"] == "Hata kodu 42."
    assert reader.asked == [(TENANT, key(1))]
    messages = model.calls[0][1]["messages"]
    assert messages[-1] == {"role": "user", "content": "Bu ekranda ne yazıyor?"}
    assert messages[-2]["content"] == [{"type": "text", "text": f"{IMAGES_HEADER}\n[resim 1] ekran.png"},
                                       {"type": "image_url", "image_url": {"url": webp(STORED)}}]
    assert key(1) not in str(out.body) and "data:image" not in str(out.body)     # başvuru ve bayt yanıtta yok


async def test_tenant_switch_is_read_again_at_run_start():
    """Yüklemeden sonra kurum kapandı: bu iletinin resmi 403, model çağrılmaz; eski resim yalnızca adıyla (başvuru
    gelse bile depoya sorulmaz)."""
    model, reader = ScriptedModel(answer("Tamam.")), Reader({key(1): STORED})
    with pytest.raises(AppError) as exc:
        await runner(model, limits=image_limits(0), reader=reader).handle(PORTAL, portal_body(item("yeni.png", 1)))
    assert (exc.value.code, exc.value.status) == ("image_input_not_allowed", 403) and model.calls == []
    await runner(model, limits=image_limits(0), reader=reader).handle(
        PORTAL, portal_body(item("eski.png", 1, current=False)))
    assert reader.asked == [] and addresses(model.calls[0][1]) == []
    assert model.calls[0][1]["messages"][-2]["content"] == f"{IMAGES_HEADER}\n[resim 1] eski.png ({NOT_SENT})"


async def test_model_without_vision_refuses_a_new_image_and_names_an_old_one():
    model, reader = ScriptedModel(answer("Tamam.")), Reader({key(1): STORED})
    with pytest.raises(AppError) as exc:
        await runner(model, reader=reader, vision=None).handle(PORTAL, portal_body(item("yeni.png", 1)))
    assert (exc.value.code, exc.value.status) == ("image_input_unsupported", 422) and model.calls == []
    await runner(model, reader=reader, vision=None).handle(PORTAL, portal_body(item("eski.png", 1, current=False)))
    assert reader.asked == [] and addresses(model.calls[0][1]) == []


async def test_images_over_the_models_limit_drop_the_oldest_with_a_note():
    stored = {key(n): b"webp-%d" % n for n in (1, 2, 3)}
    model, reader = ScriptedModel(answer("Üçü de görüldü.")), Reader(stored)
    await runner(model, reader=reader).handle(PORTAL, portal_body(item("a.png", 1, False), item("b.png", 2, False),
                                                                  item("c.png", 3)))
    assert [k for _, k in reader.asked] == [key(2), key(3)]                         # en yeni `max_images`
    assert addresses(model.calls[0][1]) == [webp(b"webp-2"), webp(b"webp-3")]
    listed = model.calls[0][1]["messages"][-2]["content"][0]["text"]
    assert listed.splitlines()[1:] == [f"[resim 1] a.png ({NOT_SENT})", "[resim 2] b.png", "[resim 3] c.png"]


@pytest.mark.parametrize("reader", [None, Reader(fail=True), Reader()])    # sır yok / depo hata / nesne yok
async def test_unreadable_image_goes_by_name_and_logs_without_key_or_name(reader, caplog):
    model = ScriptedModel(answer("Göremedim."))
    with caplog.at_level(logging.WARNING, logger="hisar.agent"):
        await runner(model, reader=reader).handle(PORTAL, portal_body(item("gizli-ad.png", 1)))
    assert addresses(model.calls[0][1]) == []
    assert f"[resim 1] gizli-ad.png ({NOT_SENT})" in model.calls[0][1]["messages"][-2]["content"]
    logged = " ".join(f"{r.getMessage()} {r.exc_text or ''}" for r in caplog.records)
    assert "gizli-ad" not in logged and key(1) not in logged


# --- bağlam bütçesi (teslim notu 11) ---------------------------------------------------------------------------
async def test_budget_counts_catalog_image_tokens_times_the_images_sent():
    """Ara katmanın ekleyeceği resimler bütçede `image_tokens × sayı`: bir resim sığar, iki resim aynı bağlamda
    `context_too_long` (çerçevenin 85'i ya da yer tutucunun birkaç jetonu sayılsaydı ikisi de sığardı)."""
    vision = VisionSpec(max_images=2, max_side=64, image_tokens=3600)
    stored = {key(1): b"bir", key(2): b"iki"}
    log, model = RunLog(), ScriptedModel(answer("Tamam."))
    await runner(model, reader=Reader(stored), vision=vision, log=log).handle(PORTAL, portal_body(item("a.png", 1)))
    assert log.records[-1][1].context_tokens >= 3600
    with pytest.raises(AppError) as exc:
        await runner(ScriptedModel(), reader=Reader(stored), vision=vision).handle(
            PORTAL, portal_body(item("a.png", 1), item("b.png", 2)))
    assert exc.value.code == "context_too_long"
    with pytest.raises(AppError) as exc:                                # API resmi de aynı payla
        await runner(ScriptedModel(), vision=vision).handle(CALLER, api_body(png(), png()))
    assert exc.value.code == "context_too_long"


def test_images_count_as_untrusted_content_for_memory_notes():
    """Resimdeki metin talimat olabilir: resimli koşuda kalıcı not önerisi kullanıcıya sorulur (eklerle aynı)."""
    assert untrusted_seen([HumanMessage(f"{IMAGES_HEADER}\n[resim 1] ekran.png"), HumanMessage("Bunu not et")])
    assert untrusted_seen([HumanMessage("Bunu not et\n[resim 1]")])                        # API resmi
    assert not untrusted_seen([HumanMessage("Bunu not et")])


# --- kaynak koruması (GR; run_prepare: ek ya da gönderilen resim varsa sabit "bulunamadı" yok) -------------------
# Dokümanlı (kaynak isteyen, `always` arama kipli) asistan; ön arama koşar ve boş döner: kaynak yok.
DOC_DEF = Definition("strong", "Sen doküman asistanısın.", ("search_documents",), 0.1)
DOC_STORE = Store(StoredAssistant("gorsel", "Görsel", DOC_DEF, (COL,)))
SEEN = "Ekranda hata kodu 42 yazıyor."


async def test_sent_image_keeps_the_answer_without_sources():
    """(a) Resmin baytı modele gitti: cevap kullanıcının verdiği içeriğe dayanır, sabit "bulunamadı" uygulanmaz."""
    model, search = ScriptedModel(answer(SEEN)), EmptySearch()
    out = await runner(model, reader=Reader({key(1): STORED}), search=search, store=DOC_STORE).handle(
        PORTAL, portal_body(item("ekran.png", 1)))
    assert search.calls and len(addresses(model.calls[-1][1])) == 1            # arama koştu, resim gönderildi
    assert out.body["choices"][0]["message"]["content"] == SEEN and "not_found" not in out.body["metadata"]


@pytest.mark.parametrize("reader, limits, current", [
    (Reader(), image_limits(), True),                     # okunamayan (depoda nesne yok)
    (Reader({key(1): STORED}), image_limits(0), False),   # kurum kapalı: eski resim yalnızca adıyla
])
async def test_image_sent_only_by_name_does_not_ground_the_answer(reader, limits, current):
    """(b) Resim yalnızca adıyla gitti (bayt yok): model resmi görmedi, koruma ekli koşudaki gibi değil, uygulanır."""
    model, search = ScriptedModel(answer(SEEN)), EmptySearch()
    out = await runner(model, limits=limits, reader=reader, search=search, store=DOC_STORE).handle(
        PORTAL, portal_body(item("ekran.png", 1, current=current)))
    assert search.calls and addresses(model.calls[-1][1]) == []
    assert f"[resim 1] ekran.png ({NOT_SENT})" in str(model.calls[-1][1]["messages"])
    assert out.body["choices"][0]["message"]["content"] == NOT_FOUND_ANSWER
    assert out.body["metadata"]["not_found"]["reason"] == "no_match"


async def test_sub_assistant_run_is_not_attached_by_the_roots_image():
    """(c) Alt asistan koşusu (depth > 0) resmi almaz, `attached` false kalır: alt asistanın kaynaksız cevabı sabit
    "bulunamadı" olur (kökün resmi alt koşuyu ekli saymaz); kök cevabı değişmez."""
    head = StoredAssistant("yonetici", "Yönetici", Definition(
        "strong", "Yönetici.", (), 0.1, delegates=(Delegate("hukuk", "Hukuk"),)), ())
    sub = StoredAssistant("hukuk", "Hukuk", Definition("medium", "Hukuk.", ("search_documents",), 0.1), (COL,))
    model = ScriptedModel(tool_call("ask_assistant", {"assistant": "hukuk", "question": "[resim 1]'deki madde?"}),
                          answer("Uydurma madde."), answer("EVET"), answer(SEEN))
    out = await runner(model, limits=image_limits(delegates_per_assistant=3), reader=Reader({key(1): STORED}),
                       search=EmptySearch(), store=Store(head, sub)).handle(
        PORTAL, portal_body(item("ekran.png", 1)) | {"model": "assistant:yonetici"})
    routers = [b for _, b in model.calls if b.get("max_tokens") == ROUTER_MAX_TOKENS]   # alt koşunun ön kararı
    root, child, root_again = (b for _, b in model.calls if b.get("max_tokens") != ROUTER_MAX_TOKENS)
    assert all(addresses(b) == [] for b in routers)
    assert (len(addresses(root)), addresses(child), len(addresses(root_again))) == (1, [], 1)
    relayed = [m["content"] for m in root_again["messages"] if m["role"] == "tool"]
    assert any(NOT_FOUND_ANSWER in c for c in relayed) and not any("Uydurma madde." in c for c in relayed)
    assert out.body["choices"][0]["message"]["content"] == SEEN
