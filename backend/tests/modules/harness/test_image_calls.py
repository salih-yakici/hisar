"""Resim baytı hangi çağrıda (GR adım 11, teslim notu 12; security koşul 9): yalnızca kök koşunun ana model çağrısı.
Yedek model, arama ön kararı, bağlam özeti, planlayıcı, alt görev ve alt asistan gövdesinde `image_url` yok; akış
olaylarında, checkpoint'te (portal ve K5), koşu kaydında ve DBOS girdisinde bayt yok."""
import base64
import json
import uuid
from dataclasses import replace

from langgraph.checkpoint.memory import InMemorySaver

from modules.harness.domain import assistant as assistants
from modules.harness.ports import StoredAssistant
from modules.harness.services.agent_runner import AgentRunner, ConcurrencyGate
from modules.harness.services.image_input import ImageInput
from modules.harness.services.retrieval_router import ROUTER_MAX_TOKENS
from modules.harness.services.run_service import Accepted
from modules.studio.contract import Definition, Delegate, PlanMode, RetrievalMode
from tests.agent_service.fakes import checkpoints_of
from tests.modules.harness.test_agent_runner import (
    COL,
    Library,
    ScriptedModel,
    Search,
    Store,
    answer,
    outage,
    tool_call,
)
from tests.modules.harness.test_image_input import cleaner, png
from tests.modules.harness.test_image_run import (
    CALLER,
    PORTAL,
    STORED,
    VISION,
    Reader,
    addresses,
    api_body,
    image_limits,
    item,
    key,
    portal_body,
)
from tests.modules.harness.test_mcp_write import API, ARGS, WRITE_DEF, Client, Dir, Pending
from tests.modules.harness.test_runs import Store as RunStore
from tests.modules.harness.test_runs import service

SUMMARY_MARK = "Özetlenecek iletiler"
B64 = base64.b64encode(STORED).decode()
APPROVE_DEF = replace(WRITE_DEF, model="strong", api_write="approve")


def runner(model, *, store=None, limits=None, reader=None, context=32768, **kw):
    limits = limits or image_limits()
    return AgentRunner(model, limits, Search(), Library(), ConcurrencyGate(), store or Store(),
                       model_context=lambda role: context, model_vision=lambda role: VISION,
                       images=ImageInput(limits, cleaner(), reader or Reader({key(1): STORED})), **kw)


def studio(slug, definition):
    return StoredAssistant(slug, slug.upper(), definition, ())


def bodies(model):
    return [b for _, b in model.calls]


def leaked(text: str) -> bool:
    return "data:image" in text or B64[:12] in text


# --- yalnızca ana çağrı -----------------------------------------------------------------------------------------
async def test_fallback_model_gets_the_placeholder_not_the_image(monkeypatch):
    monkeypatch.setitem(assistants.BUILTIN_ASSISTANTS, "document-assistant", replace(
        assistants.DOCUMENT_ASSISTANT, require_sources=False, retrieval=RetrievalMode.AUTO))
    model = ScriptedModel(outage(), answer("Yedekten."))
    await runner(model, limits=image_limits(agent_fallback_enabled=1),
                 model_fallback=lambda role: "hisar-yedek").handle(
        PORTAL, portal_body(item("ekran.png", 1)) | {"model": "assistant:document-assistant"})
    first, last = bodies(model)[0], bodies(model)[-1]
    assert first["model"] != "hisar-yedek" and len(addresses(first)) == 1
    assert last["model"] == "hisar-yedek" and addresses(last) == [] and not leaked(json.dumps(last))
    assert "[resim 1] ekran.png" in json.dumps(last, ensure_ascii=False)          # yedek adını görür


async def test_fallback_with_its_own_vision_gets_the_image():
    model = ScriptedModel(outage(), answer("Yedekten."))
    await runner(model, limits=image_limits(agent_fallback_enabled=1), model_fallback=lambda role: "hisar-yedek",
                 fallback_vision=lambda name: VISION if name == "hisar-yedek" else None,
                 store=Store(studio("gorsel", Definition("strong", "Görsel.", (), 0.1)))).handle(
        PORTAL, portal_body(item("ekran.png", 1)) | {"model": "assistant:gorsel"})
    assert [(b["model"] == "hisar-yedek", len(addresses(b))) for b in bodies(model)] == [(False, 1), (True, 1)]


async def test_summary_call_gets_no_image(monkeypatch):
    monkeypatch.setitem(assistants.BUILTIN_ASSISTANTS, "document-assistant", replace(
        assistants.DOCUMENT_ASSISTANT, model="strong", require_sources=False, retrieval=RetrievalMode.AUTO))
    history = [{"role": r, "content": f"eski {i} " + "x" * 400} for i in range(6) for r in ("user", "assistant")]
    body = api_body(png()) | {"model": "assistant:document-assistant"}
    body["messages"] = [*history, *body["messages"]]
    model = ScriptedModel(answer("## ÖZET\nEski konuşma."), answer("Kırmızı."))
    await runner(model, limits=image_limits(context_summary_trigger_pct=10, context_summary_keep_pct=10),
                 context=16384).handle(CALLER, body)
    summary, main = bodies(model)
    assert SUMMARY_MARK in summary["messages"][-1]["content"] and addresses(summary) == []
    assert len(addresses(main)) == 1


async def test_routed_pre_decision_gets_no_image(monkeypatch):
    monkeypatch.setitem(assistants.BUILTIN_ASSISTANTS, "document-assistant", replace(
        assistants.DOCUMENT_ASSISTANT, model="strong", require_sources=False, retrieval=RetrievalMode.ROUTED,
        tools=("search_documents",)))
    model = ScriptedModel(answer("HAYIR"), answer("Kırmızı."))
    await runner(model).handle(CALLER, api_body(png()) | {"model": "assistant:document-assistant",
                                                         "metadata": {"collection_ids": [str(COL)]}})
    router = [b for b in bodies(model) if b.get("max_tokens") == ROUTER_MAX_TOKENS]
    main = [b for b in bodies(model) if b.get("max_tokens") != ROUTER_MAX_TOKENS]
    assert len(router) == 1 and addresses(router[0]) == []
    assert [len(addresses(b)) for b in main] == [1]


def _plan_call(*steps):
    return tool_call("PlanDraft", {"goal": "Rapor", "steps": list(steps), "assumptions": [], "questions": []},
                     cid="pd")


def _done():
    return tool_call("SubTaskResult", {"summary": "Tamam", "findings": [], "files": [], "status": "done"}, cid="sr")


async def test_planner_and_plan_step_get_no_image_the_root_does():
    definition = Definition("strong", "Sen analistsin.", (), 0.1, plan_mode=PlanMode.ALWAYS)
    model = ScriptedModel(_plan_call({"content": "Oku [resim 1]", "skill": "general"}), _done(), answer("Bitti."))
    await runner(model, store=Store(studio("analist", definition)), checkpoints=checkpoints_of(None)).handle(
        PORTAL, portal_body(item("ekran.png", 1)) | {"model": "assistant:analist"})
    plan, step, final = bodies(model)
    assert "# Plan" in plan["messages"][0]["content"] and addresses(plan) == []
    assert "Bu adım: Oku [resim 1]" in json.dumps(step["messages"], ensure_ascii=False) and addresses(step) == []
    assert len(addresses(final)) == 1


async def test_sub_assistant_gets_no_image_the_root_does():
    """Model soruya yer tutucuyu yazsa da alt koşuda resim katmanı yok (yalnızca kök koşu)."""
    head = studio("yonetici", Definition("strong", "Yönetici.", (), 0.1, delegates=(Delegate("hukuk", "Hukuk"),)))
    sub = studio("hukuk", Definition("medium", "Hukuk.", (), 0.1))
    model = ScriptedModel(tool_call("ask_assistant", {"assistant": "hukuk", "question": "[resim 1]'deki madde?"}),
                          answer("On dört."), answer("On dört gün."))
    await runner(model, limits=image_limits(delegates_per_assistant=3), store=Store(head, sub)).handle(
        CALLER, api_body(png()) | {"model": "assistant:yonetici"})
    root, child, root_again = bodies(model)
    assert (len(addresses(root)), addresses(child), len(addresses(root_again))) == (1, [], 1)


# --- akış, checkpoint, koşu kaydı, DBOS -------------------------------------------------------------------------
async def test_stream_events_carry_no_image():
    model = ScriptedModel(answer("Hata kodu 42."))
    out = await runner(model, store=Store(studio("gorsel", Definition("strong", "Görsel.", (), 0.1)))).handle(
        PORTAL, portal_body(item("ekran.png", 1)) | {"model": "assistant:gorsel", "stream": True})
    raw = b"".join([c async for c in out.chunks]).decode()
    assert "Hata kodu 42." in raw and not leaked(raw) and key(1) not in raw
    assert len(addresses(bodies(model)[0])) == 1


def _saved(saver: InMemorySaver) -> str:
    """Checkpoint ve bekleyen yazımların ham (serileştirilmiş) içeriği."""
    return repr(saver.storage) + repr(saver.writes) + repr(saver.blobs)


def _write_runner(model, saver, pending, *, definition=APPROVE_DEF, reader=None):
    limits = image_limits(mcp_action_ttl_s=900)
    return AgentRunner(model, limits, Search(), Library(), ConcurrencyGate(),
                       Store(StoredAssistant("jira-asistani", "Jira", definition, ())), {}, Dir(), Client(),
                       pending=pending, checkpoints=checkpoints_of(saver), model_context=lambda role: 32768,
                       model_vision=lambda role: VISION, images=ImageInput(limits, cleaner(), reader))


async def test_portal_checkpoint_holds_the_placeholder_not_the_image():
    saver, pending = InMemorySaver(), Pending()
    model = ScriptedModel(tool_call("jira__createJiraIssue", ARGS))
    out = await _write_runner(model, saver, pending, reader=Reader({key(1): STORED})).handle(
        PORTAL, portal_body(item("ekran.png", 1), text="Ekrandaki hatayı Jira'ya yaz") | {
            "model": "assistant:jira-asistani"})
    assert out.body["metadata"]["pending_action"] and len(addresses(bodies(model)[0])) == 1
    saved = _saved(saver)
    assert "[resim 1] ekran.png" in saved and STORED.decode() not in saved and B64[:12] not in saved
    assert "data:image" not in saved and key(1) not in saved


async def test_api_checkpoint_run_input_and_resume_hold_no_image():
    """K5: onaya düşen `/v1/chat/completions` koşusu — checkpoint ve `runs.input` yer tutucuyla; devamda istek belleği
    yok, model resmin yerine adını görür (docs/03 notu)."""
    saver, pending, store = InMemorySaver(), Pending(), RunStore()
    first = ScriptedModel(tool_call("jira__createJiraIssue", ARGS))
    image = png()
    body = api_body(image, text="Bu ekrandaki hatayı Jira'ya yaz") | {"model": "assistant:jira-asistani"}
    out = await _write_runner(first, saver, pending).handle(CALLER, body)
    assert len(addresses(bodies(first)[0])) == 1
    image_b64 = base64.b64encode(image).decode()
    saved = _saved(saver)
    assert "[resim 1]" in saved and "data:image" not in saved and image_b64[:12] not in saved
    resumed = ScriptedModel(answer("SCRUM-12 açıldı."))
    svc = service(lambda caller, b, **kw: _write_runner(resumed, saver, pending).handle(caller, b, **kw), store)
    adopted = await svc.adopt(CALLER, body, out.body)
    run_id = uuid.UUID(adopted["metadata"]["hisar"]["run_id"])
    assert "data:image" not in json.dumps(store.rows[run_id].input)
    done = await svc.act(CALLER, run_id, uuid.UUID(adopted["metadata"]["pending_action"]["id"]),
                         {"decision": "approve"})
    assert done.run["status"] == "completed" and all(addresses(b) == [] for b in bodies(resumed))
    assert "data:image" not in _saved(saver)


async def test_background_run_input_and_dbos_args_never_carry_image_references():
    """DBOS girdisi: `/v1/runs` arka plan koşusu yalnızca metin ve kimlik taşır; gövdedeki `metadata.attachments`
    (resim başvurusu) koşu girdisine ve işçinin gövdesine geçmez (resim başvurusu yalnızca portal sohbetinde)."""
    store, seen = RunStore(), []

    async def handle(caller, body, **kw):
        seen.append(body)
        return await runner(ScriptedModel(answer("Bitti."))).handle(caller, body, **kw)
    svc = service(handle, store)
    accepted = await svc.start(API, {"model": "assistant:document-assistant", "input": "x", "background": True,
                                     "metadata": {"attachments": [item("ekran.png", 1)]}})
    assert isinstance(accepted, Accepted)
    (job,) = store.jobs
    rid = uuid.UUID(accepted.run["id"])
    assert job.args == (str(API.tenant_id), str(rid))                                  # DBOS'ta yalnızca kimlik
    assert "image" not in json.dumps(store.rows[rid].input) and key(1) not in json.dumps(store.exec[rid])
    await svc.execute_queued(API.tenant_id, rid)
    assert seen and "attachments" not in json.dumps(seen[0])                       # işçinin gövdesinde de yok
