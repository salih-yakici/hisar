"""GDS adım 2: portal genel sohbetinde kişinin düşünme seviyesi (kabul 3). Sıra kişi > kurum > modelin varsayılanı;
listede olmayan ya da okunamayan seçim kurumun değerine düşer. Kişiden gelen seviye kurumdan gelenle aynı gövdeleri
üretir (ai-quality şart 3); değerlendirme, ses, API, görev ve arka plan koşusu kaydı hiç okumaz (şart 4)."""
import json
import logging
from dataclasses import replace

import pytest

from hisar_core.limits import Limit
from modules.harness.services import assistant_resolver
from modules.harness.services.agent_runner import AgentRunner, ConcurrencyGate
from modules.harness.services.long_memory import settings_prefix
from modules.harness.services.retrieval_router import ROUTER_MAX_TOKENS
from modules.studio.contract import Definition, Delegate, RetrievalMode, VoiceChannel
from tests.agent_service.fakes import checkpoints_of
from tests.modules.harness.test_agent_runner import (
    CALLER,
    COL,
    TENANT,
    Library,
    Limits,
    ScriptedModel,
    Search,
    Store,
    answer,
    body,
    tool_call,
)
from tests.modules.harness.test_general_portal import ALL_OFF, ALL_ON, GENERAL, PORTAL, setup
from tests.modules.harness.test_reasoning_call import (
    EMPTY,
    HIGH,
    LOW,
    NONE,
    STRONG,
    SUMMARY_MARK,
    XHIGH,
    _done,
    _plan_call,
    level,
    specs,
    studio,
)
from tests.modules.harness.test_shared_project import Memory, project


class Saved:
    """Kişinin saklı seviyesi; okunan her kaydı sayar."""

    def __init__(self, value=None, error=None):
        self.value, self.error, self.calls = value, error, []

    async def __call__(self, tenant_id, prefix, key):
        self.calls.append((tenant_id, prefix, key))
        if self.error is not None:
            raise self.error
        return self.value


def runner(model, saved, tenant=None, *assistants, settings=ALL_OFF, collections=(), limits=None, **kw):
    store = Store(*assistants, setup=setup(replace(settings, reasoning_effort=tenant), collections))
    return AgentRunner(model, limits or Limits(), Search(), Library(), ConcurrencyGate(), store,
                       model_context=lambda role: 16384, model_reasoning=specs, saved_reasoning=saved, **kw)


async def _first_level(saved, tenant, caller=PORTAL, model_id=GENERAL, assistants=(), **request):
    model = ScriptedModel(answer("Merhaba."))
    await runner(model, saved, tenant, *assistants).handle(caller, body(model=model_id, **request))
    return level(model.calls[0][1])


# --- sıra: kişi > kurum > modelin varsayılanı -----------------------------------------------------------------------
@pytest.mark.parametrize(("person", "tenant", "expected", "dropped"), [
    ("high", LOW, "high", None),
    ("none", HIGH, "none", None),                       # açıkça Kapalı, kurumun değerini ezer
    (None, LOW, "low", None),                           # seçmemiş → kurumun seçimi
    (None, None, None, None),                           # ikisi de boş → alan gitmez, modelin varsayılanı
    ("high", None, "high", None),
    (str(XHIGH), LOW, "low", "xhigh"),                  # modelin listesinde yok → kurumun değeri
    ("bozuk", None, None, "bozuk"),
])
async def test_persons_level_then_the_tenants_then_the_models_default(caplog, person, tenant, expected, dropped):
    saved = Saved(person)
    with caplog.at_level(logging.INFO, logger="hisar.agent"):
        assert await _first_level(saved, tenant) == expected
    assert saved.calls == [(TENANT, settings_prefix(TENANT, "u-ayse"), "settings")]
    records = [r for r in caplog.records if r.getMessage() == "agent.reasoning_dropped"]
    assert [(r.role, r.level) for r in records] == ([("strong", dropped)] if dropped else [])


async def test_unreadable_choice_runs_with_the_tenants_level_and_is_logged(caplog):
    with caplog.at_level(logging.WARNING, logger="hisar.agent"):
        assert await _first_level(Saved(error=ConnectionError("db")), LOW) == "low"
    record = next(r for r in caplog.records if r.getMessage() == "agent.chat_preference_failed")
    assert record.exc_info is not None


async def test_caller_without_a_person_uses_the_tenants_level():
    saved = Saved("high")
    assert await _first_level(saved, LOW, replace(PORTAL, user=None)) == "low" and saved.calls == []


async def test_choice_applies_with_memory_off_and_in_a_shared_project():
    """Tercih bellek değil: kurum belleği kapatsa da, paylaşılan projede bellek kapansa da kişinin seviyesi gider."""
    memory = await Memory().seed()
    limits = Limits(memory_enabled=0)
    limits.values |= {Limit.PROJECTS_PER_USER: 20, Limit.PROJECT_INSTRUCTIONS_CHARS: 20_000}
    model = ScriptedModel(answer("Merhaba."))
    await runner(model, Saved("high"), LOW, limits=limits, stores=memory).handle(
        PORTAL, body(model=GENERAL, metadata=project(shared=True)))
    assert level(model.calls[0][1]) == "high" and memory.opened == 0


# --- eşdeğerlik: kişiden gelen seviye = kurumdan gelen seviye (şart 3) ------------------------------------------------
SOURCES = [("high", LOW), (None, HIGH)]                 # (kişi, kurum): ikisinde de beklenen seviye `high`


@pytest.mark.parametrize("effort", [NONE, LOW, HIGH])
async def test_the_resolved_definition_is_the_same_from_either_source(effort):
    """Seviye çağrılara yalnızca tanımdan gider: tanım eşitse bütün çağrı türleri eşittir."""
    seen = []
    for person, tenant in ((str(effort), None), (str(effort), next(e for e in STRONG.levels if e != effort)),
                           (None, effort)):
        agent = runner(ScriptedModel(), Saved(person), tenant, settings=ALL_ON, collections=(COL,),
                       limits=Limits(web_search_allowed=1))
        seen.append(await agent._resolver.resolve(PORTAL, "general-assistant", body(model=GENERAL), "portal"))
    assert seen[0] == seen[1] == seen[2] and seen[0][0].reasoning_effort == effort


@pytest.mark.parametrize(("person", "tenant"), SOURCES)
async def test_planner_step_and_root_think_at_the_chosen_level(person, tenant):
    model = ScriptedModel(tool_call("write_todos", {"goal": "Rapor"}, cid="p1"),
                          _plan_call({"content": "Oku", "skill": "general"}), _done(), answer("Bitti."))
    await runner(model, Saved(person), tenant, settings=replace(ALL_OFF, plan_mode_allowed=True),
                 checkpoints=checkpoints_of(None)).handle(PORTAL, body(model=GENERAL))
    calls = [b for _, b in model.calls]
    assert "# Plan" in calls[1]["messages"][0]["content"]                                    # planlayıcı
    assert "Bu adım: Oku" in json.dumps(calls[2]["messages"], ensure_ascii=False)            # alt görev
    assert [level(b) for b in calls] == ["high"] * 4


@pytest.mark.parametrize(("person", "tenant"), SOURCES)
async def test_summary_and_fallback_stay_plain(person, tenant):
    history = [{"role": r, "content": f"eski {i} " + "x" * 400} for i in range(6) for r in ("user", "assistant")] + [
        {"role": "user", "content": "Yıllık izin kaç gün?"}]
    model = ScriptedModel(answer("## ÖZET\nEski konuşma."), answer("On dört gün."))
    await runner(model, Saved(person), tenant, limits=Limits(
        context_summary_trigger_pct=10, context_summary_keep_pct=10)).handle(
        PORTAL, body(model=GENERAL, messages=history))
    summary, main = (b for _, b in model.calls)
    assert SUMMARY_MARK in summary["messages"][-1]["content"] and (level(summary), level(main)) == (None, "high")

    model = ScriptedModel(EMPTY, EMPTY, answer("Yedekten."))
    await runner(model, Saved(person), tenant, limits=Limits(agent_empty_retries=1, agent_fallback_enabled=1),
                 model_fallback=lambda role: "hisar-yedek").handle(PORTAL, body(model=GENERAL))
    first, last = model.calls[0][1], model.calls[-1][1]
    assert last["model"] == "hisar-yedek" and (level(first), level(last)) == ("high", None)


def _general_with(monkeypatch, **fields):
    """Genel sohbetin bugün taşımadığı alanlar (routed kip, alt asistan) kişiden gelen seviyeyle denensin diye."""
    build = assistant_resolver.portal_general_assistant
    monkeypatch.setattr(assistant_resolver, "portal_general_assistant",
                        lambda *args, **kw: replace(build(*args, **kw), **fields))


@pytest.mark.parametrize(("person", "tenant"), SOURCES)
async def test_routed_pre_decision_does_not_think(monkeypatch, person, tenant):
    _general_with(monkeypatch, retrieval=RetrievalMode.ROUTED)
    model = ScriptedModel(answer("HAYIR"), answer("Merhaba!"))
    await runner(model, Saved(person), tenant, settings=replace(ALL_OFF, documents=True), collections=(COL,)).handle(
        PORTAL, body(model=GENERAL, messages=[{"role": "user", "content": "merhaba"}]))
    seen = [(b.get("max_tokens") == ROUTER_MAX_TOKENS, level(b)) for _, b in model.calls]
    assert seen == [(True, None), (False, "high")]


@pytest.mark.parametrize("own", [None, LOW])
async def test_persons_level_does_not_leak_into_a_sub_assistant(monkeypatch, own):
    _general_with(monkeypatch, delegates=(Delegate("hukuk", "Hukuk sorusu"),))
    legal = studio("hukuk", Definition("medium", "Hukuk.", (), 0.1, reasoning_effort=own))
    model = ScriptedModel(tool_call("ask_assistant", {"assistant": "hukuk", "question": "İzin?"}), answer("On dört."),
                          answer("On dört gün."))
    await runner(model, Saved("high"), None, legal, limits=Limits(delegates_per_assistant=3)).handle(
        PORTAL, body(model=GENERAL))
    assert [level(b) for _, b in model.calls] == ["high", own, "high"]


# --- kanal ayrımı (şart 4) -------------------------------------------------------------------------------------------
@pytest.mark.parametrize(("caller", "channel"), [
    (PORTAL, "eval"),                                                     # değerlendirme (kurumun ölçümü, rozet)
    (PORTAL, "voice"),                                                    # genel sohbette sesli görüşme
    (replace(PORTAL, background=True), "eval"),                           # değerlendirme işi (kullanıcısız)
    (CALLER, None),                                                       # API anahtarı
    (replace(CALLER, user="u-ayse"), None),
    (replace(CALLER, purpose="task", user="u-ayse", task_id="t1"), None),   # otonom görev, sahibinin kimliğiyle
])
async def test_other_channels_never_read_the_persons_choice(caller, channel):
    saved = Saved("high")
    meta = {"hisar_channel": channel} if channel else {}
    assert await _first_level(saved, LOW, caller, metadata=meta) is None and saved.calls == []


@pytest.mark.parametrize(("channel", "expected"), [(None, "low"), ("eval", "low"), ("voice", "none")])
async def test_assistants_keep_their_own_level(channel, expected):
    """Kişinin seçimi yalnızca genel sohbetin; asistan (şablon ölçümü dahil) kendi tanımıyla koşar."""
    saved = Saved("high")
    ik = studio("ik", Definition("strong", "Sen İK asistanısın.", (), 0.1, reasoning_effort=LOW,
                                 voice=VoiceChannel(reasoning_effort=NONE)))
    meta = {"hisar_channel": channel} if channel else {}
    assert await _first_level(saved, None, model_id="assistant:ik", assistants=(ik,), metadata=meta) == expected
    assert saved.calls == []
