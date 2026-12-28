"""ADR-050, AHD: güvenilirlik — boş cevap ve geçersiz araç argümanında aynı istek yeniden gider, yedek yalnız kesintide,
kurtarılamazsa sessiz "tamamlandı" yerine `empty_answer`; koşu izi içeriksiz (araç adı, süre, sonuç)."""
import asyncio

import pytest
from langgraph.checkpoint.memory import InMemorySaver

from hisar_core.errors import AppError
from modules.harness.domain import assistant as assistants
from modules.harness.ports import StoredAssistant
from modules.harness.services.agent_runner import AgentRunner, ConcurrencyGate
from tests.agent_service.fakes import checkpoints_of
from tests.modules.harness.test_agent_runner import (
    CALLER,
    Library,
    Limits,
    RunLog,
    ScriptedModel,
    Search,
    Store,
    answer,
    body,
    outage,
    tool_call,
)
from tests.modules.harness.test_mcp_write import PORTAL, WRITE_DEF, Client, Dir, Pending, ask

EMPTY = {"role": "assistant", "content": ""}


def runner(model, log, retries=2, fallback=1, fallback_name=lambda role: "hisar-yedek" if role == "strong" else None):
    return AgentRunner(model, Limits(agent_empty_retries=retries, agent_fallback_enabled=fallback), Search(),
                       Library(), ConcurrencyGate(), Store(), run_log=log, model_fallback=fallback_name, model_context=lambda role: 16384)


def write_runner(model, log, retries=2, max_turns=8):
    """Yazma yolu olan kurulum (Jira asistanı, portal, onaylı yazma)."""
    return AgentRunner(model, Limits(agent_empty_retries=retries, agent_max_turns=max_turns, mcp_action_ttl_s=900),
                       Search(), Library(), ConcurrencyGate(), Store(StoredAssistant("jira-asistani", "Jira", WRITE_DEF, ())),
                       {}, Dir(), Client(), pending=Pending(), checkpoints=checkpoints_of(InMemorySaver()), run_log=log,
                       model_context=lambda role: 16384)


@pytest.fixture(autouse=True)
def builtin(monkeypatch):
    monkeypatch.setitem(assistants.BUILTIN_ASSISTANTS, "document-assistant", assistants.DOCUMENT_ASSISTANT)


async def test_empty_answer_is_retried_and_trace_is_contentless():
    log = RunLog()
    model = ScriptedModel(EMPTY, tool_call("search_documents", {"query": "gizli soru"}), answer("On dört [1]."))
    out = await runner(model, log).handle(CALLER, body())
    assert out.body["choices"][0]["message"]["content"] == "On dört [1]."
    run = log.records[-1][1]
    assert run.retries == 1 and run.finish == "answered" and run.turns == 3 and not run.fallback_used
    kinds = [e["k"] for e in run.timeline]
    assert kinds.count("model") == 3 and "retry" in kinds and "tool" in kinds
    tool = next(e for e in run.timeline if e["k"] == "tool" and e["tool"] == "search_documents")
    assert tool["ok"] and tool["ms"] >= 0
    assert "gizli soru" not in repr(run) and "On dört" not in repr(run)            # ANAYASA §7.7


@pytest.mark.parametrize("stream", [False, True])
async def test_fallback_answers_an_outage_and_the_record_says_so(stream):
    log = RunLog()
    model = ScriptedModel(outage(), answer("Yedekten [1]."))
    out = await runner(model, log, retries=2).handle(CALLER, body(stream=stream))
    if stream:
        assert "Yedekten" in b"".join([c async for c in out.chunks]).decode()
    else:
        assert out.body["choices"][0]["message"]["content"] == "Yedekten [1]."
    run = log.records[-1][1]
    assert [b["model"] == "hisar-yedek" for _, b in model.calls] == [False, True]
    assert run.fallback_used and run.retries == 0 and run.turns == 1
    events = [e for e in run.timeline if e["k"] in ("fallback", "model")]
    assert [e["k"] for e in events] == ["fallback", "model"]
    assert events[0]["reason"] == "gateway_unavailable" and events[1]["fallback"]


async def test_empty_answers_end_as_an_error_without_the_fallback():
    log = RunLog()
    model = ScriptedModel(EMPTY, EMPTY, EMPTY)
    with pytest.raises(AppError) as e:
        await runner(model, log, retries=2).handle(CALLER, body())
    assert e.value.code == "empty_answer" and len(model.calls) == 3
    run = log.records[-1][1]
    assert run.outcome == "error" and run.finish == "empty" and run.error_category == "model"
    assert run.retries == 2 and not run.fallback_used and run.turns == 3            # iz hatada da kayıtlı


async def test_outage_of_both_models_is_the_outage_error():
    model = ScriptedModel(outage(), outage())
    with pytest.raises(AppError) as e:
        await runner(model, RunLog()).handle(CALLER, body())
    assert e.value.code == "gateway_unavailable" and len(model.calls) == 2


async def test_no_fallback_when_disabled_or_role_has_none():
    log = RunLog()
    with pytest.raises(AppError):
        await runner(ScriptedModel(EMPTY, EMPTY), log, retries=1, fallback=0).handle(CALLER, body())
    assert not log.records[-1][1].fallback_used
    with pytest.raises(AppError):
        await runner(ScriptedModel(EMPTY), log, retries=0, fallback_name=lambda role: None).handle(CALLER, body())


async def test_invalid_tool_arguments_are_retried_not_run_with_empty_args():
    log = RunLog()
    bad = {"role": "assistant", "content": None, "tool_calls": [{"id": "c1", "type": "function", "function": {
        "name": "search_documents", "arguments": "{query: bozuk"}}]}
    model = ScriptedModel(bad, tool_call("search_documents", {"query": "izin"}), answer("On dört [1]."))
    out = await runner(model, log).handle(CALLER, body())
    steps = out.body["metadata"]["steps"]
    assert all(s["arguments"] != {} for s in steps if s["tool"] == "search_documents")
    assert any(e.get("reason") == "invalid_args" for e in log.records[-1][1].timeline)


async def test_stream_that_never_starts_takes_no_gate_slot():
    """ADR-087: akışta kapıya akışın içinde girilir; akış hiç başlatılmazsa (istek kesildi) kapıda yer tutulmaz.
    Başlayan akış bitince bir kez bırakır."""
    from modules.harness.services.agent_runner import ConcurrencyGate
    from tests.modules.harness.test_agent_runner import CALLER, TENANT, answer, body
    from tests.modules.harness.test_agent_runner import runner as plain

    gate = ConcurrencyGate()
    out = await plain(ScriptedModel(answer("x")), gate=gate).handle(CALLER, body(stream=True))
    assert gate._leases[TENANT] == {}                                     # akış başlamadı: yer yok
    async for _ in out.chunks:
        pass
    assert gate._leases[TENANT] == {}


async def test_release_leaves_once_stops_the_heartbeat_and_survives_a_failing_gate():
    """ADR-050, DZ3 A2: bırakma bir kez ve yalnızca kendi kirası; yaşam sinyali durur. Kapıya ulaşılamazsa hata
    cevabı bozmaz (kira LEASE_S sonra kendiliğinden düşer). İptale dayanıklılık `Gate.leave`'in sözleşmesi
    (tests/contracts/harness/test_gate.py)."""
    from modules.harness.services.gate_lease import GateLease
    from tests.modules.harness.test_agent_runner import TENANT

    class Gate:
        def __init__(self, down=False):
            self.left, self.down = [], down

        async def leave(self, tenant_id, lease):
            if self.down:
                raise ConnectionError("redis yok")
            self.left.append(lease)

    gate = Gate()
    lease = GateLease(gate, TENANT, "kira-1", 60)
    lease.start()
    await lease.release()
    await lease.release()                                # ikinci bırakma etkisiz
    await asyncio.sleep(0)
    assert gate.left == ["kira-1"] and lease._beat.cancelled()
    await GateLease(Gate(down=True), TENANT, "kira-2", 60).release()


async def test_heartbeat_renews_the_lease_until_the_longest_run(monkeypatch):
    """DZ3 A2: kira koşu sürdükçe tazelenir; en uzun koşu süresinde tazeleme durur (takılı koşu kapıyı süresiz
    tutmaz), kira düşmüşse de durur."""
    from modules.harness.services import gate_lease
    from modules.harness.services.agent_runner import ConcurrencyGate
    from tests.modules.harness.test_agent_runner import TENANT

    monkeypatch.setattr(gate_lease, "HEARTBEAT_S", 0.01)
    gate, renewed = ConcurrencyGate(), []
    held = await gate.enter(TENANT, 1)
    real = gate.renew

    async def renew(tenant_id, lease):
        renewed.append(lease)
        return await real(tenant_id, lease)
    gate.renew = renew
    lease = gate_lease.GateLease(gate, TENANT, held, max_run_s=0.05)
    lease.start()
    await asyncio.sleep(0.15)
    assert 1 <= len(renewed) <= 5 and set(renewed) == {held} and lease._beat.done()
    await lease.release()
    assert gate._leases[TENANT] == {}

    lost = gate_lease.GateLease(gate, TENANT, "yok", max_run_s=10)          # bırakılmış / düşmüş kira
    lost.start()
    await asyncio.sleep(0.05)
    assert lost._beat.done()


FAKE_LINK = "Excel dosyasını hazırladım: [İndir](output/buyume_orani.xlsx)"


@pytest.mark.parametrize("text", [FAKE_LINK, "Bu verileri bir Excel dosyasına koydum. İşte Excel dosyası:",
                                  "Aşağıdaki karttan onayla ya da vazgeç.", "Kaydı açtım.",
                                  "I've submitted the leave request."])
@pytest.mark.parametrize("max_turns", [8, 1], ids=["normal", "sinirda"])
async def test_claims_reach_the_user_as_written_and_evidence_stays_in_the_record(text, max_turns):
    """AHD: modelin dosya, onay ve yazma sözü okunmaz: cevap aynen gider, yeniden istenmez, yedeğe geçilmez. Kanıt
    koşunun alanlarındadır: dosya, onay kartı ve yazma adımı yok."""
    log = RunLog()
    model = ScriptedModel(tool_call("jira__searchJiraIssuesUsingJql", {"jql": "x"}), answer(text))
    out = await write_runner(model, log, max_turns=max_turns).handle(PORTAL, ask())
    meta, run = out.body["metadata"], log.records[-1][1]
    assert out.body["choices"][0]["message"]["content"] == text and len(model.calls) == 2
    assert "problems" not in meta["context"] and run.retries == 0 and not run.fallback_used
    assert "files" not in meta and "pending_action" not in meta
    assert [s["tool"] for s in meta["steps"]] == ["mcp:Atlassian Cloud/searchJiraIssuesUsingJql"]


async def test_problems_reach_metadata_without_content():
    """DG: ajan katmanının yakaladığı sorunlar cevabın tanı bloğunda (neden adı, içerik yok); değerlendirme okur."""
    log = RunLog()
    out = await write_runner(ScriptedModel(EMPTY, answer("Sprint alanı boş.")), log).handle(
        PORTAL, ask())
    assert out.body["metadata"]["context"]["problems"] == ["empty"]
    clean = await write_runner(ScriptedModel(answer("Sprint alanı boş.")), RunLog()).handle(PORTAL, ask())
    assert "problems" not in clean.body["metadata"]["context"]


def test_agent_client_reads_problems():
    from modules.conversations.adapters.agent_client import _answer

    reply = _answer({"messages": [{"content": "x"}], "hisar": {"context": {"problems": ["invalid_args", 3]}}})
    assert reply.problems == ("invalid_args",)


async def test_conditional_promise_is_not_retried():
    """AM6: "paylaşın, kontrol edeyim" meşru cevap; yeniden istenmez (ölçüm 2026-11-01: 12 tetiklenmenin 12'si yanlış)."""
    log = RunLog()
    text = "Personel numaranızı paylaşın, hemen kontrol edeyim."
    out = await runner(ScriptedModel(answer(text)), log).handle(CALLER, body())
    assert out.body["choices"][0]["message"]["content"] == text
    assert not any(e.get("k") == "retry" for e in log.records[-1][1].timeline)
