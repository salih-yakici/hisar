"""Saat aracı `current_time` (KSD2 K4, tasarım E): her asistan çalıştırmasında şemada, kurumun saat diliminde sonuç,
onaysız, adımını kendisi yazar; kaynak koruması listesine girmez (`GROUNDED_WITHOUT_SOURCES`, bulgu 1 yol a). Gerçek
motor (`create_agent` + ara katmanlar), sahte portlarla (`test_agent_runner` düzeni)."""
from dataclasses import replace
from datetime import UTC, datetime

from modules.harness.domain import assistant as assistants
from modules.harness.domain.grounding import GROUNDED_WITHOUT_SOURCES
from modules.harness.ports import StoredAssistant
from modules.harness.services.agent_runner import AgentRunner, ConcurrencyGate
from modules.studio.contract import Definition, Delegate, RetrievalMode
from tests.contracts.platform.fakes import FakeTenantTimezones
from tests.modules.harness.test_agent_runner import (
    CALLER,
    COL,
    EmptySearch,
    Library,
    Limits,
    ScriptedModel,
    Search,
    Store,
    _routed_calls,
    answer,
    body,
    tool_call,
)

# Tokyo'da yıl geçişi: 31 Aralık 2026 20:05 UTC → 1 Ocak 2027 Cuma 05:05 (Europe/Istanbul dışında bir dilim)
NOW = datetime(2026, 12, 31, 20, 5, tzinfo=UTC)
TOKYO_NOW = "Şu an: 1 Ocak 2027 Cuma, 05:05 (Asia/Tokyo)."
BARE = StoredAssistant("sohbet", "Sohbet", Definition("medium", "Sen sohbet asistanısın.", (), 0.1), ())


def _runner(model, store=None, search=None, limits=None):
    return AgentRunner(model, limits or Limits(), search or Search(), Library(), ConcurrencyGate(), store or Store(),
                       now=lambda: NOW, zones=FakeTenantTimezones({CALLER.tenant_id: "Asia/Tokyo"}),
                       model_context=lambda role: 16384)


def _names(call):
    return [t["function"]["name"] for t in call[1].get("tools") or []]


def test_clock_tool_is_not_a_grounding_step():
    assert "current_time" not in GROUNDED_WITHOUT_SOURCES


async def test_toolless_assistant_gets_the_clock_in_the_tenant_zone_without_approval():
    """Araçsız asistanda da şemada yalnızca saat aracı var (okuma aracı yok); sonuç kurumun diliminde, adım
    `current_time`, onay istenmez."""
    model = ScriptedModel(tool_call("current_time", {}), answer("Saat 05:05."))
    out = await _runner(model, Store(BARE)).handle(CALLER, body(model="assistant:sohbet"))
    assert _names(model.calls[0]) == ["current_time"]
    assert model.calls[1][1]["messages"][-1] == {"role": "tool", "tool_call_id": "c1", "content": TOKYO_NOW}
    meta = out.body["metadata"]
    assert [(s["tool"], s["ok"]) for s in meta["steps"]] == [("current_time", True)]
    assert meta.get("pending_action") is None
    assert out.body["choices"][0]["message"]["content"] == "Saat 05:05."


async def test_sub_assistant_run_has_the_clock_tool_too():
    boss = StoredAssistant("yonetici", "Yönetici", Definition("medium", "Yönetici.", (), 0.1,
                                                               delegates=(Delegate("hukuk", "Hukuk sorusu"),)), (COL,))
    legal = StoredAssistant("hukuk", "Hukuk", Definition("medium", "Hukuk.", (), 0.1), ())
    model = ScriptedModel(tool_call("ask_assistant", {"assistant": "hukuk", "question": "Saat kaç?"}),
                          answer("05:05."), answer("Hukuk asistanı: 05:05."))
    await _runner(model, Store(boss, legal), limits=Limits(delegates_per_assistant=3)).handle(
        CALLER, body(model="assistant:yonetici"))
    root, sub = _names(model.calls[0]), _names(model.calls[1])
    assert "current_time" in root and "ask_assistant" in root
    assert sub == ["current_time"]                                   # alt asistan kendi çalıştırmasında


# --- Kaynak koruması (doküman asistanı, gerçek motor) -------------------------------------------------------------
def _document(monkeypatch, mode):
    monkeypatch.setitem(assistants.BUILTIN_ASSISTANTS, "document-assistant",
                        replace(assistants.DOCUMENT_ASSISTANT, retrieval=mode, require_sources=True))


async def test_auto_mode_clock_only_gets_no_fixed_answer(monkeypatch):
    """`auto` + yalnızca saat aracı: arama koşmadı, koruma uygulanmaz; modelin cevabı gider."""
    _document(monkeypatch, RetrievalMode.AUTO)
    model, search = ScriptedModel(tool_call("current_time", {}), answer("Saat 05:05.")), Search()
    out = await _runner(model, search=search).handle(CALLER, body(messages=[{"role": "user", "content": "Saat kaç?"}]))
    assert search.calls == [] and out.body["choices"][0]["message"]["content"] == "Saat 05:05."


async def test_always_mode_router_no_keeps_the_clock_answer(monkeypatch):
    """`always` + boş ön arama + saat aracı + ön kontrol `HAYIR` (`needs_documents` yanlış): sabit cevap yok."""
    _document(monkeypatch, RetrievalMode.ALWAYS)
    model = ScriptedModel(tool_call("current_time", {}), answer("Saat 05:05."), answer("HAYIR"))
    out = await _runner(model, search=EmptySearch()).handle(
        CALLER, body(messages=[{"role": "user", "content": "Saat kaç?"}]))
    assert len(_routed_calls(model)) == 1
    assert out.body["choices"][0]["message"]["content"] == "Saat 05:05."


async def test_empty_model_search_plus_clock_still_gets_the_fixed_not_found(monkeypatch):
    """Karma (denetmen önerisi: `auto`, model kendisi arar): arama boş + saat aracı çağrıldı → saat aracı dayanak
    sayılmaz, sabit "bulunamadı" döner (korumayı ölçer; ön karar yok)."""
    _document(monkeypatch, RetrievalMode.AUTO)
    model = ScriptedModel(tool_call("search_documents", {"query": "izin"}), tool_call("current_time", {}, cid="c2"),
                          answer("Genellikle yirmi gün."))
    out = await _runner(model, search=EmptySearch()).handle(CALLER, body())
    assert _routed_calls(model) == []
    assert [s["tool"] for s in out.body["metadata"]["steps"]] == ["search_documents", "current_time"]
    assert out.body["choices"][0]["message"]["content"] == assistants.NOT_FOUND_ANSWER
