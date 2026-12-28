"""Geçersiz araç argümanı (ADR-050 madde 1, AHD): kural akışlı ve akışsız yolda aynı. Çerçeve akıştaki yarım JSON'u
onarır (`parse_partial_json`); onarılmış, yani eksik değerli çağrı çalışmaz. İletideki çağrılardan biri geçersizse
hiçbiri çalışmaz. Ölçüm birleşmiş son iletide ve koşunun sonunda (dış çağrı, onay kartı) yapılır."""
import json
import uuid
from dataclasses import replace

import pytest
from langchain_core.language_models.chat_models import agenerate_from_stream
from langchain_core.messages import AIMessage, HumanMessage

from hisar_core.errors import AppError
from modules.harness.services.gateway_model import GatewayChatModel, to_langchain, to_openai
from modules.studio.contract import PlanMode
from tests.modules.harness.test_agent_runner import CALLER, ScriptedModel, answer, tool_call
from tests.modules.harness.test_mcp_write import API, PORTAL, Client, Pending, ask
from tests.modules.harness.test_plan import PLAN_CALL, PLAN_DEF, plan, step
from tests.modules.harness.test_plan import build as plan_runner
from tests.modules.harness.test_stale_approval import ARGS, CRM, World, streamed
from tests.modules.harness.test_subtask_write import _runner as subtask_runner

HALF = '{"ad": "Ayşe", "tutar": 10'
BROKEN = {"yarim": HALF, "degersiz": '{"ad": ', "dizi": '["Ayşe"]', "duz_yazi": "Ayşe için aç",
          "ham_satir_sonu": '{"ad": "Ayşe\nYılmaz"}'}
SOUND = json.dumps(ARGS)
AUTO = replace(CRM, api_write="auto", api_auto_tools=("kayit_ac",))

everywhere = pytest.mark.parametrize("stream", [False, True], ids=["akissiz", "akisli"])
broken = pytest.mark.parametrize("raw", BROKEN.values(), ids=BROKEN)
# Tek bozuk çağrı ve sağlamla birlikte, iki sırayla
mixes = pytest.mark.parametrize("raws", [(HALF,), (SOUND, HALF), (HALF, SOUND)], ids=["tek", "saglam_once", "bozuk_once"])
texts = pytest.mark.parametrize("text", [None, "Talebi açıyorum"], ids=["metinsiz", "metinli"])


def calling(name, *raws, text=None, ids=("c0", "c1")):
    """Argümanları ham dizge olarak verilen çağrılar."""
    return {"role": "assistant", "content": text, "tool_calls": [
        {"id": i, "type": "function", "function": {"name": name, "arguments": raw}}
        for i, raw in zip(ids, raws, strict=False)]}


async def merged(message, stream, history=()):
    """Modelin tek iletisi; akışta çerçevenin parçaları birleştirdiği hali."""
    model = GatewayChatModel(gateway=ScriptedModel(message), caller=CALLER, model_name="hisar-x")
    messages = [*history, HumanMessage("Aç")]
    result = await (agenerate_from_stream(model._astream(messages)) if stream else model._agenerate(messages))
    return result.generations[0].message


async def finished(run, stream):
    """Koşunun metadata'sı; bozuk çağrıdan başka şey yazmayan modelde tek kabul edilen hata `empty_answer`."""
    try:
        out = await run
        return await streamed(out) if stream else out.body["metadata"]
    except AppError as exc:
        assert exc.code == "empty_answer"
        return {}


# --- birleşmiş ileti -----------------------------------------------------------------------------------------------------
@everywhere
@texts
@broken
async def test_broken_argument_is_never_repaired(raw, text, stream):
    message = await merged(calling("f", raw, text=text), stream)
    assert message.tool_calls == [] and [(c["name"], c["id"]) for c in message.invalid_tool_calls] == [("f", "c0")]
    assert message.content.strip() == (text or "")


@everywhere
@pytest.mark.parametrize("raws", [(SOUND, HALF), (HALF, SOUND)])
async def test_one_broken_call_invalidates_the_whole_message(raws, stream):
    message = await merged(calling("f", *raws), stream)
    assert message.tool_calls == [] and {c["id"] for c in message.invalid_tool_calls} == {"c0", "c1"}


@everywhere
@pytest.mark.parametrize("raw,args", [("", {}), ("{}", {}), (SOUND, ARGS),
                                      ('{"ad": "Ayşe", "alt": {"n": [1, 2.5, null]}}',
                                       {"ad": "Ayşe", "alt": {"n": [1, 2.5, None]}})])
async def test_sound_arguments_arrive_unchanged(raw, args, stream):
    message = await merged(calling("f", raw, SOUND), stream)
    assert [(c["args"], c["id"]) for c in message.tool_calls] == [(args, "c0"), (ARGS, "c1")]
    assert message.invalid_tool_calls == []


@everywhere
@pytest.mark.parametrize("raws", [(SOUND, SOUND), (SOUND, HALF)], ids=["saglam", "bozuk"])
async def test_repeated_or_missing_call_id_still_becomes_unique(raws, stream):
    """CY: konuşmada geçmiş ya da boş kimlik yeniden üretilir; geçersiz çağrıda da, bir kez."""
    past = AIMessage(content="", tool_calls=[{"name": "f", "args": {}, "id": "c0", "type": "tool_call"}])
    message = await merged(calling("f", *raws, ids=("c0", "")), stream, [past])
    ids = [c["id"] for c in (*message.tool_calls, *message.invalid_tool_calls)]
    assert len(set(ids)) == 2 and all(i.startswith("call_") for i in ids)


def test_history_keeps_sound_calls_paired_with_their_results():
    """Kural yalnız modelin yeni cevabında: geçmişteki sağlam çağrı düşmez, araç sonucu çağrısız kalmaz."""
    history = [{"role": "user", "content": "Aç"}, calling("f", SOUND, HALF),
               {"role": "tool", "tool_call_id": "c0", "content": "Açıldı"}]
    _, call, result = to_langchain(history)
    assert [c["id"] for c in call.tool_calls] == ["c0"] == [result.tool_call_id]
    assert [c["id"] for c in call.invalid_tool_calls] == ["c1"]
    assert [c["id"] for c in to_openai(call)["tool_calls"]] == [to_openai(result)["tool_call_id"]]


async def test_last_chunk_still_carries_the_calls():
    """`run_layers.stream_graph` araç turunu parçanın `tool_call_chunks` alanından tanır; geçersiz çağrıda da."""
    for raw in (SOUND, HALF):
        model = GatewayChatModel(gateway=ScriptedModel(calling("f", raw)), caller=CALLER, model_name="hisar-x")
        *_, last = [c.message async for c in model._astream([HumanMessage("Aç")])]
        assert last.chunk_position == "last" and [c["id"] for c in last.tool_call_chunks] == ["c0"]


# --- koşunun sonu --------------------------------------------------------------------------------------------------------
@everywhere
@mixes
@texts
@pytest.mark.parametrize("retries", [0, 2])
@pytest.mark.parametrize("definition,caller", [(AUTO, API), (CRM, PORTAL)], ids=["onaysiz_api", "portal"])
async def test_nothing_is_written_and_no_card_opens(definition, caller, retries, text, raws, stream):
    """Deneme hakkı bitince de: onaysız yazan API asistanında dış çağrı yok, portalda onay kartı yok."""
    world = World(definition, caller=caller)
    world.stream, world.limits = stream, {"agent_empty_retries": retries}
    model = ScriptedModel(*[calling("crm__kayit_ac", *raws, text=text)] * (retries + 1))
    try:
        meta = await world.handle(model)
    except AppError as exc:
        assert exc.code == "empty_answer"
        meta = {}
    assert len(model.calls) >= retries + 1 and world.client.calls == []
    assert world.pending.proposed == 0 and "pending_action" not in meta


@everywhere
async def test_sound_write_still_runs_without_approval(stream):
    """Karşı sınama: aynı kurulumda sağlam çağrı tam bir kez gider."""
    world = World(AUTO, caller=API)
    world.stream = stream
    await world.handle(ScriptedModel(calling("crm__kayit_ac", SOUND), answer("Açıldı.")))
    assert [args for _, _, args in world.client.calls] == [ARGS]


@everywhere
@mixes
async def test_subtask_does_not_write_with_a_broken_argument(raws, stream):
    client, pending = Client(), Pending()
    model = ScriptedModel(tool_call("sub_task", {"skill": "kayit", "task": "Aç"}),
                          calling("jira__createJiraIssue", *raws), answer("Bitti."))
    out = subtask_runner(model, client, pending).handle(PORTAL, ask() | {"stream": stream}, run_id=uuid.uuid4())
    meta = await finished(out, stream)
    assert len(model.calls) == 3 and client.calls == []              # kök, alt görev, kökün cevabı
    assert pending.proposed == 0 and "pending_action" not in meta


@everywhere
@pytest.mark.parametrize("with_sound", [False, True], ids=["tek", "saglamla"])
async def test_planner_does_not_run_a_broken_draft(with_sound, stream):
    """Yarım taslak onarılsaydı eksik plan yürürdü; planlayıcı yeniden denenir, alt görev açılmaz."""
    draft = plan(step("Bülteni oku", id="a"))["tool_calls"][0]["function"]["arguments"]
    raws = (draft[:-2], draft) if with_sound else (draft[:-2],)
    model = ScriptedModel(PLAN_CALL, *[calling("PlanDraft", *raws)] * 2, answer("Bitti."))
    out = plan_runner(model, replace(PLAN_DEF, plan_mode=PlanMode.WHEN_NEEDED)).handle(PORTAL, ask() | {"stream": stream})
    meta = await finished(out, stream)
    assert not [s for s in meta.get("steps", []) if s["tool"].startswith("sub_task")]
    assert ["# Plan" in c[1]["messages"][0]["content"] for c in model.calls] == [False, True, True, False]
