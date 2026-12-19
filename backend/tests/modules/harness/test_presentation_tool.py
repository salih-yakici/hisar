"""Sunum aracı `create_presentation` (SM adım 10, ADR-108): verilme koşulları (kurulum, tanım, teslim kanalı —
değerlendirme, görev ve seste yok), geçersiz yapının modele yol + nedenle araç hatası olması ve koşunun sürmesi,
dosyanın `generated_files`'a kullanıcıyla yazılması, dosya sınırı, alt asistandan köke aktarım, yapının ve metnin
loglanmaması. Çizici sahte `PresentationRenderer`; yapı doğrulayıcı ve şema bağlamadaki gibi docgen'in taşıma
katmanından; son test gerçek docgen-service uygulamasına karşı (HTTP istemcisi, iş belirteci)."""
import asyncio
import io
import logging
from dataclasses import replace
from types import SimpleNamespace

import httpx
import pytest
from pptx import Presentation

from apps.agent_service.config import AgentSettings
from apps.agent_service.wiring import infra
from hisar_core.errors import AppError
from hisar_core.limits import Limit
from modules.docgen.adapters.http_renderer import HttpPresentationRenderer
from modules.docgen.adapters.http_transport import HttpDocgenTransport
from modules.docgen.api.deck_wire import DECKS, deck_from_json
from modules.docgen.contract import DeckError, RenderedDeck
from modules.harness.domain.agent import AgentResult
from modules.harness.domain.file_quota import FileQuota
from modules.harness.domain.presentation import (
    CREATE_PRESENTATION,
    DESCRIPTION,
    FILES_FULL,
    TEMPLATE_INVALID,
    TEMPLATE_NOT_FOUND,
    UNAVAILABLE,
    file_name,
)
from modules.harness.ports import GeneratedFile, StoredAssistant
from modules.harness.services.agent_runner import AgentRunner, ConcurrencyGate
from modules.harness.services.presentation_tool import PresentationPorts
from modules.harness.services.sub_run import absorb
from modules.studio.contract import Definition, Delegate
from tests.modules.docgen.service_support import BASE, TOKENS, job_tokens, world
from tests.modules.docgen.service_support import renderer as docgen_renderer
from tests.modules.docgen.support import payload, slide
from tests.modules.harness.test_agent_eval import VersionedStore
from tests.modules.harness.test_agent_runner import (
    CALLER,
    PORTAL_USER,
    FakeFiles,
    Library,
    Limits,
    ScriptedModel,
    Search,
    Store,
    answer,
    code_limits,
    code_sandbox,
    tool_call,
)

SLUG = "sunumcu"
PPTX = "application/vnd.openxmlformats-officedocument.presentationml.presentation"
DECK_DEF = Definition("medium", "Sunum hazırlarsın.", (CREATE_PRESENTATION,), 0.1)
SECRET = "Gizli satış hedefi Zümrüt"
VALID = payload(slide("cover", title=SECRET), slide("chart"))
SLIDES = len(VALID["slides"])
DESCRIPTION_MIN = 40               # araç açıklaması en az 40 karakter ve ne zaman kullanılacağını söyler


class Renderer:
    """Sahte `PresentationRenderer`: çağrıları kaydeder; verilen hatayı ya da sabit dosyayı döner."""

    def __init__(self, fail: Exception | None = None, delay_s: float = 0) -> None:
        self.calls, self.fail, self.delay_s = [], fail, delay_s

    async def render(self, tenant_id, deck):
        self.calls.append((tenant_id, deck))
        await asyncio.sleep(self.delay_s)
        if self.fail is not None:
            raise self.fail
        return RenderedDeck(filename="Sunum.pptx", content=b"PK-sunum", slide_count=len(deck.slides))

    async def preview_html(self, tenant_id, deck):
        raise AssertionError("A2'de önizleme kullanılmaz")


CLIENT_S = 5.0                     # docgen istemcisinin süresi (bağlamada `docgen_timeout_s` + pay)


def ports(fail: Exception | None = None, rend=None, timeout_s: float = CLIENT_S) -> PresentationPorts:
    return PresentationPorts(rend or Renderer(fail), deck_from_json, DECKS.json_schema(), timeout_s)


def limits(**over):
    return Limits(**{"sandbox_output_files_max": 5, "sandbox_output_max_bytes": 1_000_000,
                     "sandbox_output_retention_days": 7, "delegates_per_assistant": 3,
                     "presentations_allowed": 1, **over})          # kurum açmış (GY 9b; kapalısı ayrı testte)


def runner(model, deck_ports, files=None, definition=DECK_DEF, store=None, lim=None):
    return AgentRunner(model, lim or limits(), Search(), Library(), ConcurrencyGate(),
                       store or Store(StoredAssistant(SLUG, "Sunumcu", definition, ())), {}, None, None,
                       files=files if files is not None else FakeFiles(), model_context=lambda role: 32768,
                       presentation=deck_ports)


def ask(model=f"assistant:{SLUG}", **meta):
    return {"model": model, "messages": [{"role": "user", "content": "Satış sunumu hazırla"}],
            **({"metadata": meta} if meta else {})}


def names(call):
    return {t["function"]["name"] for t in call[1].get("tools") or []}


def tool_messages(model):
    return [m["content"] for m in model.calls[-1][1]["messages"] if m["role"] == "tool"]


async def test_tool_renders_and_delivers_the_file_to_the_user():
    rend, files = Renderer(), FakeFiles()
    model = ScriptedModel(tool_call(CREATE_PRESENTATION, VALID), answer("Sunum hazır."))
    out = await runner(model, ports(rend=rend), files).handle(PORTAL_USER, ask())
    tool = next(t for t in model.calls[0][1]["tools"] if t["function"]["name"] == CREATE_PRESENTATION)
    assert tool["function"]["description"] == DESCRIPTION and len(DESCRIPTION) >= DESCRIPTION_MIN
    assert tool["function"]["parameters"] == DECKS.json_schema()            # şema docgen sözleşmesinden, aynen
    ((tenant, deck),) = rend.calls
    assert tenant == PORTAL_USER.tenant_id and deck.template == "default" and len(deck.slides) == SLIDES
    ((user, slug, name, data, ctype, days),) = files.saved
    assert (user, slug, name, data, ctype, days) == ("u-ayse", SLUG, "Sunum.pptx", b"PK-sunum", PPTX, 7)
    assert [f["name"] for f in out.body["metadata"]["files"]] == ["Sunum.pptx"]
    (result,) = tool_messages(model)
    assert "Sunum hazır: Sunum.pptx (2 slayt)" in result
    (step,) = out.body["metadata"]["steps"]
    assert step["tool"] == CREATE_PRESENTATION and step["ok"] is True
    assert SECRET not in str(step.get("arguments"))                         # adımda yapı ve metin yok


@pytest.mark.parametrize("bad", [
    {"schema_version": 1, "title": "S", "slides": [{"layout": "cover", "vars": {}}]},       # zorunlu alan yok
    {"schema_version": 1, "title": "S", "slides": [{"layout": "yok", "vars": {"title": "x"}}]},   # yerleşim yok
    {"schema_version": 1, "title": "S", "slides": [{"layout": "chart", "vars": {"title": "G", "chart": {
        "schema_version": 1, "type": "column", "categories": ["A"], "series": [{"name": "s", "values": ["10"]}]}}}]},
])
async def test_invalid_structure_is_a_tool_error_and_the_run_goes_on(bad):
    rend, files = Renderer(), FakeFiles()
    model = ScriptedModel(tool_call(CREATE_PRESENTATION, bad), answer("Yapıyı düzelttim, metin olarak veriyorum."))
    out = await runner(model, ports(rend=rend), files).handle(PORTAL_USER, ask())
    assert rend.calls == [] and files.saved == []                           # docgen'e gitmez, dosya yok
    (result,) = tool_messages(model)
    assert "Sunum yapısı geçersiz: slides[0]" in result and "yeniden çağır" in result
    assert out.body["choices"][0]["message"]["content"] == "Yapıyı düzelttim, metin olarak veriyorum."
    assert out.body["metadata"]["steps"][0]["ok"] is False and "files" not in out.body["metadata"]


async def test_docgen_semantic_error_returns_path_and_reason():
    error = DeckError("slides[1].vars.chart.categories[0]", "Hücre formül karakteriyle başlayamaz.")
    model = ScriptedModel(tool_call(CREATE_PRESENTATION, VALID), answer("Düzeltiyorum."))
    out = await runner(model, ports(error)).handle(PORTAL_USER, ask())
    (result,) = tool_messages(model)
    assert "slides[1].vars.chart.categories[0]: Hücre formül karakteriyle başlayamaz." in result
    assert out.body["choices"][0]["message"]["content"] == "Düzeltiyorum."


@pytest.mark.parametrize(("error", "text"), [
    (AppError("presentation_template_not_found", 404, "yok"), TEMPLATE_NOT_FOUND),
    (AppError("presentation_template_invalid", 422, "uyuşmuyor"), TEMPLATE_INVALID),
    (AppError("docgen_unavailable", 502, "ulaşılamadı"), UNAVAILABLE),
    (AppError("docgen_timeout", 504, "süre"), UNAVAILABLE),
])
async def test_docgen_failures_become_turkish_tool_errors(error, text):
    model = ScriptedModel(tool_call(CREATE_PRESENTATION, VALID), answer("Üretemedim."))
    files = FakeFiles()
    await runner(model, ports(error), files).handle(PORTAL_USER, ask())
    (result,) = tool_messages(model)
    assert text in result and files.saved == []


@pytest.mark.parametrize(("caller", "meta"), [
    (PORTAL_USER, {"hisar_channel": "eval"}),                               # değerlendirme: teslim yok
    (replace(PORTAL_USER, purpose="task", task_id="t-1"), {}),              # görev: teslim kanalı yok
    (PORTAL_USER, {"hisar_channel": "voice"}),                              # ses: dosya teslim edilmez
])
async def test_no_tool_without_a_delivery_channel(caller, meta):
    model = ScriptedModel(answer("Tamam."))
    await runner(model, ports()).handle(caller, ask(**meta))
    assert CREATE_PRESENTATION not in names(model.calls[0])


@pytest.mark.parametrize("case", ["docgen_not_bound", "not_in_definition", "no_file_store"])
async def test_no_tool_when_docgen_definition_or_store_missing(case):
    model = ScriptedModel(answer("Tamam."))
    definition = Definition("medium", "Genel.", ("calculate",), 0.1) if case == "not_in_definition" else DECK_DEF
    deck_ports = None if case == "docgen_not_bound" else ports()
    run = AgentRunner(model, limits(), Search(), Library(), ConcurrencyGate(),
                      Store(StoredAssistant(SLUG, "Sunumcu", definition, ())), {}, None, None,
                      files=None if case == "no_file_store" else FakeFiles(), model_context=lambda role: 32768,
                      presentation=deck_ports)
    await run.handle(PORTAL_USER, ask())
    assert CREATE_PRESENTATION not in names(model.calls[0])


async def test_api_caller_gets_the_file_under_its_identity():
    """API kanalında dosya çağıranın kimliğine teslim edilir (ADR-046; indirme ona). Dış sözleşme (docs/03 › Dış
    sözleşme değişiklikleri 2026-12-19): adım yalnızca `{tool, arguments: {}, ok}` (çıktı ve süre portal dışında yok),
    dosya `{id, name, size, content_type}` ve .pptx MIME."""
    files = FakeFiles()
    model = ScriptedModel(tool_call(CREATE_PRESENTATION, VALID), answer("Hazır."))
    out = await runner(model, ports(), files).handle(replace(CALLER, user="key:k-1"), ask())
    assert files.saved[0][0] == "key:k-1"
    (step,) = out.body["metadata"]["steps"]
    assert step == {"tool": CREATE_PRESENTATION, "arguments": {}, "ok": True}
    (file,) = out.body["metadata"]["files"]
    assert set(file) == {"id", "name", "size", "content_type"} and file["content_type"] == PPTX


async def test_file_limit_counts_every_file_of_the_run():
    files = FakeFiles()
    model = ScriptedModel(tool_call(CREATE_PRESENTATION, VALID, cid="c1"), tool_call(CREATE_PRESENTATION, VALID,
                                                                                         cid="c2"), answer("Bir."))
    out = await runner(model, ports(), files, lim=limits(sandbox_output_files_max=1)).handle(PORTAL_USER, ask())
    assert len(files.saved) == 1 and len(out.body["metadata"]["files"]) == 1
    assert FILES_FULL in tool_messages(model)[-1]


async def test_oversized_file_is_not_saved():
    files = FakeFiles()
    model = ScriptedModel(tool_call(CREATE_PRESENTATION, VALID), answer("Büyük."))
    await runner(model, ports(), files, lim=limits(sandbox_output_max_bytes=4)).handle(PORTAL_USER, ask())
    assert files.saved == [] and "boyut sınırını aşıyor" in tool_messages(model)[-1]


async def test_sub_assistant_file_reaches_the_root():
    """Alt asistanın ürettiği dosya kökün dosya listesine taşınır (`absorb`); kayıt kullanıcıyla."""
    root = Definition("medium", "Santral.", (), 0.1, delegates=(Delegate(SLUG, "Sunum hazırlar"),))
    store = VersionedStore({("santral", None): StoredAssistant("santral", "Santral", root, ()),
                            (SLUG, None): StoredAssistant(SLUG, "Sunumcu", DECK_DEF, ())})
    files = FakeFiles()
    model = ScriptedModel(tool_call("ask_assistant", {"assistant": SLUG, "question": "Sunum hazırla"}, cid="d1"),
                          tool_call(CREATE_PRESENTATION, VALID, cid="p1"), answer("Hazırladım."),
                          answer("Sunum hazır."))
    out = await runner(model, ports(), files, store=store).handle(PORTAL_USER, ask(model="assistant:santral"))
    assert CREATE_PRESENTATION in names(model.calls[1]) and CREATE_PRESENTATION not in names(model.calls[0])
    assert files.saved[0][:3] == ("u-ayse", SLUG, "Sunum.pptx")
    assert [f["name"] for f in out.body["metadata"]["files"]] == ["Sunum.pptx"]


async def test_file_limit_is_the_run_total_across_sub_assistants():
    """Sınır koşu toplamı: iki alt asistan, her biri bir sunum; `sandbox_output_files_max = 1` → kökte bir dosya
    (sayaç kök ve alt koşular arasında ortak, `absorb` ikinci kez saymaz)."""
    root = Definition("medium", "Santral.", (), 0.1, delegates=(Delegate(SLUG, "Sunum hazırlar"),))
    store = VersionedStore({("santral", None): StoredAssistant("santral", "Santral", root, ()),
                            (SLUG, None): StoredAssistant(SLUG, "Sunumcu", DECK_DEF, ())})
    files = FakeFiles()
    model = ScriptedModel(tool_call("ask_assistant", {"assistant": SLUG, "question": "Birinci sunum"}, cid="d1"),
                          tool_call(CREATE_PRESENTATION, VALID, cid="p1"), answer("Bir."),
                          tool_call("ask_assistant", {"assistant": SLUG, "question": "İkinci sunum"}, cid="d2"),
                          tool_call(CREATE_PRESENTATION, VALID, cid="p2"), answer("Olmadı."), answer("Tek dosya."))
    out = await runner(model, ports(), files, store=store, lim=limits(sandbox_output_files_max=1)).handle(
        PORTAL_USER, ask(model="assistant:santral"))
    assert len(files.saved) == 1 and len(out.body["metadata"]["files"]) == 1
    second_child = next(c for c in model.calls if "İkinci sunum" in str(c[1]["messages"][-2:]))
    assert second_child is not None
    assert any(FILES_FULL in str(m.get("content")) for c in model.calls for m in c[1]["messages"]
               if m["role"] == "tool")


async def test_code_output_uses_what_is_left_of_the_run_total():
    """Kod çıktısı koşu sonunda kalan yerle teslim edilir: sunum yeri aldıysa `output/` dosyası teslim edilmez."""
    files = FakeFiles()
    definition = Definition("medium", "Sunum ve kod.", (CREATE_PRESENTATION,), 0.1, code_exec=True)
    model = ScriptedModel(tool_call(CREATE_PRESENTATION, VALID, cid="p1"),
                          tool_call("run_code", {"code": "print(1)"}, cid="r1"), answer("Bitti."))
    lim = code_limits()
    lim.values[Limit.SANDBOX_OUTPUT_FILES_MAX] = 1
    lim.values[Limit.PRESENTATIONS_ALLOWED] = 1
    run = AgentRunner(model, lim, Search(), Library(), ConcurrencyGate(),
                      Store(StoredAssistant(SLUG, "Sunumcu", definition, ())), {}, None, None, sandbox=code_sandbox(),
                      files=files, model_context=lambda role: 32768, presentation=ports())
    out = await run.handle(PORTAL_USER, ask())
    assert [f["name"] for f in out.body["metadata"]["files"]] == ["Sunum.pptx"]       # sınır 1: rapor.xlsx yok
    assert [s[2] for s in files.saved] == ["Sunum.pptx"]


async def test_render_is_not_cut_by_the_general_tool_timeout():
    """Araç katmanının süresi sunumda docgen istemcisinin süresi: `tool_call_timeout_s` (1 sn) çizimi (1,5 sn) kesmez."""
    files = FakeFiles()
    model = ScriptedModel(tool_call(CREATE_PRESENTATION, VALID), answer("Hazır."))
    out = await runner(model, ports(rend=Renderer(delay_s=1.5)), files,
                       lim=limits(tool_call_timeout_s=1)).handle(PORTAL_USER, ask())
    assert out.body["metadata"]["steps"][0]["ok"] is True and len(files.saved) == 1


async def test_docgen_client_timeout_is_still_a_turkish_tool_error():
    """İstemcinin süresi dolarsa (httpx zaman aşımı → `docgen_unavailable`) model Türkçe araç hatası alır."""
    def slow(_request):
        raise httpx.ReadTimeout("süre doldu")
    transport = HttpDocgenTransport(httpx.AsyncClient(transport=httpx.MockTransport(slow)), BASE,
                                    TOKENS["agent-service"], job_tokens("docgen-agent"), timeout_s=1)
    deck_ports = PresentationPorts(HttpPresentationRenderer(transport), deck_from_json, DECKS.json_schema(), 2)
    model = ScriptedModel(tool_call(CREATE_PRESENTATION, VALID), answer("Üretemedim."))
    out = await runner(model, deck_ports).handle(PORTAL_USER, ask())
    assert UNAVAILABLE in tool_messages(model)[0] and out.body["metadata"]["steps"][0]["ok"] is False


def test_file_quota_reserves_and_gives_back():
    quota = FileQuota()
    assert quota.take(1) and not quota.take(1) and quota.room(1) == 0
    quota.give_back()
    assert quota.room(1) == 1


def test_absorb_moves_files_to_the_parent():
    parent, child = AgentResult(answer=""), AgentResult(answer="")
    parent.files.append(GeneratedFile("a", "a.xlsx", 1, "x"))
    child.files.append(GeneratedFile("b", "b.pptx", 2, PPTX))
    absorb(parent, child)
    assert [f.name for f in parent.files] == ["a.xlsx", "b.pptx"]


async def test_structure_and_text_are_not_logged(caplog):
    caplog.set_level(logging.DEBUG)
    model = ScriptedModel(tool_call(CREATE_PRESENTATION, VALID, cid="c1"),
                          tool_call(CREATE_PRESENTATION, payload(slide("cover", title=SECRET), {"layout": "yok",
                                                                 "vars": {"title": SECRET}}), cid="c2"), answer("Tamam."))
    await runner(model, ports()).handle(PORTAL_USER, ask())
    assert "agent.presentation" in caplog.text
    assert SECRET not in caplog.text and "Zümrüt" not in caplog.text and "Sunum.pptx" not in caplog.text


@pytest.mark.parametrize(("given", "expected"), [("Satış 2026.pptx", "Satış 2026.pptx"), ("../x/../a.pptx", "a.pptx"),
                                                 ("a.exe", "sunum.pptx"), (".pptx", "sunum.pptx"),
                                                 ("c:\\b\\c.pptx", "c.pptx")])
def test_file_name_keeps_only_a_pptx_basename(given, expected):
    assert file_name(given) == expected


@pytest.mark.parametrize("missing", ["presentations_enabled", "docgen_service_url", "docgen_service_token", "signer"])
def test_wiring_gives_nothing_without_flag_address_token_or_vault(missing, monkeypatch):
    """Kurulum koşulu: bayrak, adres, sürecin servis belirteci ve kasa imzası; biri eksikse araç hiç yok."""
    signer = None if missing == "signer" else SimpleNamespace(sign_jwt=None)
    monkeypatch.setattr(infra, "make_signer", lambda key: signer)
    base = {"presentations_enabled": True, "docgen_service_url": "http://docgen-service:8600",
            "docgen_service_token": "belirtec"}
    if missing != "signer":
        base[missing] = False if missing == "presentations_enabled" else None
    assert infra.build_presentation(AgentSettings(**base), httpx.AsyncClient(), "agent-service") is None
    monkeypatch.setattr(infra, "make_signer", lambda key: SimpleNamespace(sign_jwt=None))
    full = infra.build_presentation(AgentSettings(**{**base, **{
        "presentations_enabled": True, "docgen_service_url": "http://docgen-service:8600",
        "docgen_service_token": "belirtec"}}), httpx.AsyncClient(), "runs-worker")
    assert isinstance(full, PresentationPorts) and full.parameters == DECKS.json_schema()
    assert full.timeout_s > AgentSettings(**base).docgen_timeout_s           # istemci süresi dolunca Türkçe hata


async def test_tool_against_the_real_docgen_service():
    """Gerçek docgen-service (ASGI) ve HTTP istemcisi: iş belirteci çağıranın anahtarıyla, dosya PowerPoint'te
    açılır; docgen'in anlam denetimi (formül enjeksiyonu) modele araç hatası olarak döner."""
    w, files = world(), FakeFiles()
    real = PresentationPorts(docgen_renderer(w, "agent-service"), deck_from_json, DECKS.json_schema(), CLIENT_S)
    bad = payload(slide("chart", chart={"schema_version": 1, "type": "column", "categories": ["=1+1"],
                                        "series": [{"name": "Gelir", "values": [1]}]}))
    model = ScriptedModel(tool_call(CREATE_PRESENTATION, bad, cid="c1"), tool_call(CREATE_PRESENTATION, VALID,
                                                                                     cid="c2"), answer("Hazır."))
    out = await runner(model, real, files).handle(PORTAL_USER, ask())
    first, second = tool_messages(model)
    assert "slides[0].vars.chart.categories[0]" in first
    assert "Sunum hazır" in second and len(out.body["metadata"]["files"]) == 1
    deck = Presentation(io.BytesIO(files.saved[0][3]))
    assert len(deck.slides) == SLIDES and files.saved[0][4] == PPTX
