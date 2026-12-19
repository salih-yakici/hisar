"""RE adım 5: düşünme seviyesi ajan isteğinde, çağrı türüne göre (kabul 2, 4). Düşünen çağrılar: ana koşu (tanımdan;
ses kanalında ses kartından; portal genel sohbetinde kurum ayarından), PY planlayıcısı (`strong` rolünün listesiyle),
alt görev (kökün seviyesi), alt asistan (kendi tanımı). Düşünmeyen çağrılar: arama ön kararı, bağlam özeti, yedek
model. Seviye çağrıda rolün bugünkü listesiyle temizlenir; boşken, listede yokken ve yeteneksiz modelde alan hiç
gönderilmez."""
import json
import logging
from dataclasses import replace

import httpx
import pytest

from modules.harness.adapters.litellm import LiteLLMGateway
from modules.harness.domain import assistant as assistants
from modules.harness.domain.assistant import GENERAL_ASSISTANT, AssistantDefinition, portal_general_assistant
from modules.harness.ports import StoredAssistant
from modules.harness.services.agent_runner import AgentRunner, ConcurrencyGate
from modules.harness.services.retrieval_router import ROUTER_MAX_TOKENS
from modules.inference.contract import ReasoningEffort, ReasoningSpec
from modules.studio.contract import (
    GENERAL_ROLE,
    Definition,
    Delegate,
    GeneralAssistantSettings,
    GeneralAssistantSetup,
    PlanMode,
    RetrievalMode,
    VoiceChannel,
)
from tests.agent_service.fakes import checkpoints_of
from tests.modules.harness.test_agent_runner import (
    CALLER,
    COL,
    Library,
    Limits,
    ScriptedModel,
    Search,
    Store,
    answer,
    body,
    tool_call,
)

NONE, LOW, HIGH, XHIGH = (ReasoningEffort.NONE, ReasoningEffort.LOW, ReasoningEffort.HIGH, ReasoningEffort.XHIGH)
STRONG = ReasoningSpec((NONE, LOW, HIGH), NONE, HIGH)
MEDIUM = ReasoningSpec((NONE, LOW), NONE, LOW)
PORTAL = replace(CALLER, purpose="portal-chat", user="u-ayse")
EMPTY = {"role": "assistant", "content": ""}
SUMMARY_MARK = "Özetlenecek iletiler"


def specs(role: str) -> ReasoningSpec | None:
    return {"strong": STRONG, "medium": MEDIUM}.get(role)


def builtin(monkeypatch, effort, **kw):
    monkeypatch.setitem(assistants.BUILTIN_ASSISTANTS, "document-assistant", replace(
        assistants.DOCUMENT_ASSISTANT, model="strong", require_sources=False, reasoning_effort=effort,
        **{"retrieval": RetrievalMode.AUTO, **kw}))


def runner(model, *, reasoning=specs, limits=None, store=None, **kw):
    return AgentRunner(model, limits or Limits(), Search(), Library(), ConcurrencyGate(), store or Store(),
                       model_context=lambda role: 16384, model_reasoning=reasoning, **kw)


ABSENT = object()


def level(call_body: dict) -> str | None:
    """Gönderilen seviye; alan yoksa None. Alan varsa boş olamaz (boş değer gövdeye yazılmaz)."""
    value = call_body.get("reasoning_effort", ABSENT)
    assert value is not None
    return None if value is ABSENT else value


def studio(slug, definition):
    return StoredAssistant(slug, slug.upper(), definition, ())


# --- ana koşu ---------------------------------------------------------------------------------------------------
async def test_level_reaches_the_litellm_body_as_the_standard_top_level_field(monkeypatch):
    builtin(monkeypatch, HIGH)
    sent: list[dict] = []

    def litellm(request: httpx.Request) -> httpx.Response:
        sent.append(json.loads(request.content))
        return httpx.Response(200, json={"choices": [{"message": {"role": "assistant", "content": "ok"}}],
                                         "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}})

    async with httpx.AsyncClient(base_url="http://litellm", transport=httpx.MockTransport(litellm)) as client:
        await runner(LiteLLMGateway(client)).handle(CALLER, body())
    assert sent and sent[0]["reasoning_effort"] == "high"
    assert "extra_body" not in sent[0] and "chat_template_kwargs" not in sent[0]     # modele özgü alan yok


@pytest.mark.parametrize("effort,reasoning,expected,dropped", [
    (HIGH, specs, "high", False),                    # rolün listesinde → gider
    (NONE, specs, "none", False),                    # açıkça Kapalı → `none` gider (boştan farklı)
    (None, specs, None, False),                      # boş → alan yok (bugünkü gövde, sunucu varsayılanı)
    (XHIGH, specs, None, True),                      # model değişti, listede yok → gitmez, koşu sürer
    (HIGH, lambda role: None, None, True),           # yeteneği olmayan model → gitmez
])
async def test_level_is_cleaned_with_the_roles_current_list(monkeypatch, caplog, effort, reasoning, expected,
                                                            dropped):
    builtin(monkeypatch, effort)
    model = ScriptedModel(answer("ok"))
    with caplog.at_level(logging.INFO, logger="hisar.agent"):
        out = await runner(model, reasoning=reasoning).handle(CALLER, body())
    assert out.body["choices"][0]["message"]["content"] == "ok"
    assert level(model.calls[0][1]) == expected
    records = [r for r in caplog.records if r.getMessage() == "agent.reasoning_dropped"]
    assert [(r.role, r.level) for r in records] == ([("strong", str(effort))] if dropped else [])


async def test_runner_without_capability_lookup_sends_nothing(monkeypatch):
    builtin(monkeypatch, HIGH)
    model = ScriptedModel(answer("ok"))
    await AgentRunner(model, Limits(), Search(), Library(), ConcurrencyGate(), Store(),
                      model_context=lambda role: 16384).handle(CALLER, body())
    assert level(model.calls[0][1]) is None


async def test_request_field_is_ignored_on_the_assistant_path(monkeypatch):
    """Asistan yolu istekteki `reasoning_effort`'u yok sayar (docs/03): seviye yalnızca tanımdan."""
    builtin(monkeypatch, None)
    model = ScriptedModel(answer("ok"))
    await runner(model).handle(CALLER, body(reasoning_effort="high"))
    assert level(model.calls[0][1]) is None


# --- düşünmeyen çağrılar ----------------------------------------------------------------------------------------
async def test_fallback_copy_sends_no_level(monkeypatch):
    builtin(monkeypatch, HIGH)
    model = ScriptedModel(EMPTY, EMPTY, answer("Yedekten."))
    await runner(model, limits=Limits(agent_empty_retries=1, agent_fallback_enabled=1),
                 model_fallback=lambda role: "hisar-yedek").handle(CALLER, body())
    first, last = model.calls[0][1], model.calls[-1][1]
    assert first["model"] != "hisar-yedek" and level(first) == "high"
    assert last["model"] == "hisar-yedek" and level(last) is None


async def test_summary_copy_sends_no_level(monkeypatch):
    """Teslim notu 4: özet modeli ana modelin kopyası (`model_kwargs` taşınır), seviye taşınmaz."""
    builtin(monkeypatch, HIGH)
    history = [{"role": r, "content": f"eski {i} " + "x" * 400} for i in range(6) for r in ("user", "assistant")] + [
        {"role": "user", "content": "Yıllık izin kaç gün?"}]
    model = ScriptedModel(answer("## ÖZET\nEski konuşma."), answer("On dört gün."))
    await runner(model, limits=Limits(context_summary_trigger_pct=10, context_summary_keep_pct=10)).handle(
        CALLER, body(messages=history))
    summary, main = model.calls[0][1], model.calls[1][1]
    assert SUMMARY_MARK in summary["messages"][-1]["content"] and level(summary) is None
    assert SUMMARY_MARK not in json.dumps(main["messages"], ensure_ascii=False) and level(main) == "high"


async def test_routed_pre_decision_sends_no_level(monkeypatch):
    builtin(monkeypatch, HIGH, retrieval=RetrievalMode.ROUTED, tools=("search_documents",))
    model = ScriptedModel(answer("HAYIR"), answer("Merhaba!"))
    await runner(model).handle(CALLER, body(messages=[{"role": "user", "content": "merhaba"}],
                                            metadata={"collection_ids": [str(COL)]}))
    router = [b for _, b in model.calls if b.get("max_tokens") == ROUTER_MAX_TOKENS]
    main = [b for _, b in model.calls if b.get("max_tokens") != ROUTER_MAX_TOKENS]
    assert len(router) == 1 and level(router[0]) is None
    assert [level(b) for b in main] == ["high"]


# --- planlayıcı, alt görev, alt asistan -------------------------------------------------------------------------
def _plan_call(*steps):
    return tool_call("PlanDraft", {"goal": "Rapor", "steps": list(steps), "assumptions": [], "questions": []},
                     cid="pd")


def _done():
    return tool_call("SubTaskResult", {"summary": "Tamam", "findings": [], "files": [], "status": "done"}, cid="sr")


@pytest.mark.parametrize("strong,planner", [
    (STRONG, "low"),                                               # `strong` listesinde → planlayıcı da düşünür
    (ReasoningSpec((NONE, HIGH), NONE, HIGH), None),               # `strong` listesinde yok → planlayıcı göndermez
])
async def test_planner_uses_the_strong_list_and_sub_task_inherits_the_roots_level(strong, planner):
    """Teslim notu 6: planlayıcı `strong` rolüyle kurulur, seviye o rolün listesiyle temizlenir; plan adımı (alt görev)
    kökün asistanıyla, kökün seviyesini taşır (kökün rolü `medium`)."""
    definition = Definition("medium", "Sen analistsin.", (), 0.1, plan_mode=PlanMode.ALWAYS,
                            reasoning_effort=LOW)
    model = ScriptedModel(_plan_call({"content": "Oku", "skill": "general"}), _done(), answer("Bitti."))
    roles = {"strong": strong, "medium": MEDIUM}
    await runner(model, reasoning=roles.get, store=Store(studio("analist", definition)),
                 checkpoints=checkpoints_of(None)).handle(PORTAL, body(model="assistant:analist"))
    plan, step, final = (b for _, b in model.calls)
    assert "# Plan" in plan["messages"][0]["content"] and level(plan) == planner
    assert "Bu adım: Oku" in json.dumps(step["messages"], ensure_ascii=False) and level(step) == "low"
    assert level(final) == "low"


@pytest.mark.parametrize("boss,legal", [(HIGH, None), (None, LOW)])
async def test_sub_assistant_uses_its_own_definition(boss, legal):
    head = studio("yonetici", Definition("strong", "Yönetici.", (), 0.1, reasoning_effort=boss,
                                         delegates=(Delegate("hukuk", "Hukuk sorusu"),)))
    sub = studio("hukuk", Definition("medium", "Hukuk.", (), 0.1, reasoning_effort=legal))
    model = ScriptedModel(tool_call("ask_assistant", {"assistant": "hukuk", "question": "İzin?"}), answer("On dört."),
                          answer("On dört gün."))
    await runner(model, limits=Limits(delegates_per_assistant=3), store=Store(head, sub)).handle(
        CALLER, body(model="assistant:yonetici"))
    root, child, root_again = (level(b) for _, b in model.calls)
    assert (root, child, root_again) == (boss, legal, boss)


# --- kanal ve genel sohbet ---------------------------------------------------------------------------------------
@pytest.mark.parametrize("voice,channel,expected", [
    (VoiceChannel(reasoning_effort=NONE), "voice", "none"),       # ses kartının seviyesi (açıkça Kapalı)
    (VoiceChannel(reasoning_effort=LOW), "voice", "low"),
    (VoiceChannel(), "voice", None),                             # kartta seçim yok → gönderilmez (tanımınki değil)
    (None, "voice", None),                                       # ses kartı yok
    (VoiceChannel(reasoning_effort=LOW), None, "high"),          # yazılı kanal: tanımın seviyesi
])
async def test_voice_channel_uses_the_voice_cards_level(voice, channel, expected):
    definition = Definition("strong", "Sen asistansın.", (), 0.1, reasoning_effort=HIGH, voice=voice)
    model = ScriptedModel(answer("Merhaba."))
    meta = {"hisar_channel": channel} if channel else {}
    await runner(model, store=Store(studio("ik", definition))).handle(
        PORTAL, body(model="assistant:ik", messages=[{"role": "user", "content": "merhaba"}], metadata=meta))
    assert level(model.calls[0][1]) == expected


@pytest.mark.parametrize("caller,expected", [(PORTAL, "low"), (CALLER, None)])
async def test_general_chat_level_comes_from_the_tenant_setting_on_the_portal_only(caller, expected):
    """Genel sohbet (kabul 7): kurumun ayarı portal genel sohbetinde; API / görev genel asistanı seviye taşımaz."""
    setup = GeneralAssistantSetup(GeneralAssistantSettings(reasoning_effort=LOW, plan_mode_allowed=False))
    model = ScriptedModel(answer("Merhaba."))
    await runner(model, store=Store(setup=setup)).handle(caller, body(model="assistant:general-assistant"))
    assert level(model.calls[0][1]) == expected


def test_definition_to_runtime_carries_the_channel_rule():
    d = Definition("strong", "S.", (), 0.1, reasoning_effort=HIGH, voice=VoiceChannel(reasoning_effort=LOW))
    assert AssistantDefinition.from_definition("a", "A", d).reasoning_effort == HIGH
    assert AssistantDefinition.from_definition("a", "A", d, voice=True).reasoning_effort == LOW
    plain = Definition("strong", "S.", (), 0.1)
    assert AssistantDefinition.from_definition("a", "A", plain).reasoning_effort is None
    assert portal_general_assistant(GeneralAssistantSettings(), ()).reasoning_effort is None
    assert portal_general_assistant(GeneralAssistantSettings(reasoning_effort=HIGH), ()).reasoning_effort == HIGH


async def test_draft_run_sends_its_level():
    spec = Definition("strong", "Taslak", (), 0.1).to_dict() | {"reasoning_effort": "high"}
    model = ScriptedModel(answer("ok"))
    await runner(model).handle(PORTAL, body(model="assistant:draft", metadata={"draft": {"definition": spec}}))
    assert level(model.calls[0][1]) == "high"


def test_general_chat_runs_on_the_role_studio_checks_its_level_against():
    """Genel sohbetin seviyesi studio'da `GENERAL_ROLE`'ün listesiyle kaydedilir, harness aynı rolle çağırır ve
    temizler: iki tanım ayrışırsa kaydedilen seviye çağrıda sessizce düşer."""
    assert GENERAL_ASSISTANT.model == GENERAL_ROLE
    assert portal_general_assistant(GeneralAssistantSettings(), ()).model == GENERAL_ROLE
