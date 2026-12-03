"""ADR-050: güvenilirlik — boş cevap ve geçersiz araç argümanı aynı turda yeniden istenir, tükenince yedek rol,
kurtarılamazsa sessiz "tamamlandı" yerine `empty_answer`; koşu izi içeriksiz (araç adı, süre, sonuç)."""
import asyncio

import pytest

from hisar_core.errors import AppError
from modules.harness.domain import assistant as assistants
from modules.harness.services.agent_runner import AgentRunner, ConcurrencyGate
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
    tool_call,
)

EMPTY = {"role": "assistant", "content": ""}


def runner(model, log, retries=2, fallback=1, fallback_name=lambda role: "hisar-yedek" if role == "strong" else None):
    return AgentRunner(model, Limits(agent_empty_retries=retries, agent_fallback_enabled=fallback), Search(),
                       Library(), ConcurrencyGate(), Store(), run_log=log, model_fallback=fallback_name, model_context=lambda role: 16384)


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


async def test_fallback_role_is_tried_once_then_empty_answer_error_is_recorded():
    log = RunLog()
    model = ScriptedModel(EMPTY, EMPTY, EMPTY, answer("Yedekten [1]."))
    out = await runner(model, log, retries=2).handle(CALLER, body())
    assert out.body["choices"][0]["message"]["content"] == "Yedekten [1]."
    assert model.calls[-1][1]["model"] == "hisar-yedek" and log.records[-1][1].fallback_used

    with pytest.raises(AppError) as e:
        await runner(ScriptedModel(EMPTY, EMPTY, EMPTY, EMPTY), log, retries=2).handle(CALLER, body())
    assert e.value.code == "empty_answer"
    run = log.records[-1][1]
    assert run.outcome == "error" and run.finish == "empty" and run.error_category == "model"
    assert run.retries == 2 and run.fallback_used and run.turns == 4                # iz hatada da kayıtlı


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


async def test_fabricated_file_link_is_retried_then_honest_message():
    """SB: model aracı çağırmadan dosya bağlantısı yazarsa yeniden istenir; denemeler tükenirse sahte bağlantı yerine
    dürüst ileti gider (canlıda yerel modelde görüldü, 2026-10-16)."""
    from modules.harness.services.answer_checks import FILE_NOT_PRODUCED

    log = RunLog()
    out = await runner(ScriptedModel(answer(FAKE_LINK), answer("Büyüme %10.")), log).handle(CALLER, body())
    assert out.body["choices"][0]["message"]["content"] == "Büyüme %10."
    assert any(e.get("reason") == "fabricated_file" for e in log.records[-1][1].timeline)

    out = await runner(ScriptedModel(*[answer(FAKE_LINK)] * 4), log, retries=2).handle(CALLER, body())
    content = out.body["choices"][0]["message"]["content"]
    assert content == FILE_NOT_PRODUCED and "output/" not in content
    assert log.records[-1][1].fallback_used                                        # yedek model de denendi


def test_file_link_after_successful_code_step_is_allowed():
    from langchain_core.messages import AIMessage, ToolMessage

    from modules.harness.services.answer_checks import produced_file, response_problem

    reply = AIMessage(content=FAKE_LINK)
    ok = ToolMessage(content="tamam", name="run_code", tool_call_id="c1")
    failed = ToolMessage(content="hata", name="run_code", tool_call_id="c2", status="error")
    search = ToolMessage(content="x", name="search_documents", tool_call_id="c3")
    assert response_problem(reply, limited=False, file_made=produced_file([failed, ok])) is None
    assert response_problem(reply, limited=False, file_made=produced_file([failed, search])) == "fabricated_file"
    assert response_problem(reply, limited=True, file_made=produced_file([])) == "fabricated_file"   # tur sınırında da
    code_in_answer = AIMessage(content="```python\ndf.to_excel('output/b.xlsx')\n```\nBu kod çalıştırılacak.")
    assert response_problem(code_in_answer, limited=False, file_made=produced_file([])) == "fabricated_file"   # aracı çağırmadan kod
    plain_code = AIMessage(content="```python\nprint(6*7)\n```")
    assert response_problem(plain_code, limited=False, file_made=produced_file([])) is None          # kod yazdırmak serbest
    external = AIMessage(content="Kaynak: [rapor](https://ornek.com/rapor.pdf)")
    assert response_problem(external, limited=False, file_made=produced_file([])) is None            # dış bağlantı serbest


async def test_fabricated_approval_is_retried_then_honest_message():
    """Model aracı çağırmadan sistemin onay cümlesini (geçmişten) yazarsa yeniden istenir; denemeler tükenirse sahte
    "onay bekliyor" yerine dürüst ileti gider — kart olmadan onay istenmez (sunucu, Jira asistanı, 2026-10-18)."""
    from modules.harness.services.answer_checks import APPROVAL_NOT_PROPOSED, AWAITING_APPROVAL

    log = RunLog()
    out = await runner(ScriptedModel(answer(AWAITING_APPROVAL), answer("Öncelikler: 1, 2, 3.")), log).handle(
        CALLER, body())
    assert out.body["choices"][0]["message"]["content"] == "Öncelikler: 1, 2, 3."
    assert any(e.get("reason") == "fabricated_approval" for e in log.records[-1][1].timeline)

    out = await runner(ScriptedModel(*[answer(AWAITING_APPROVAL)] * 4), log, retries=2).handle(CALLER, body())
    assert out.body["choices"][0]["message"]["content"] == APPROVAL_NOT_PROPOSED


@pytest.mark.parametrize("text, flagged", [
    ("Bu işlem için onayın gerekiyor; aşağıdaki karttan onayla ya da vazgeç.", True),
    ("Kartı oluşturmak için onayınızı bekliyorum.", True),
    ("Değişikliği onayınıza sunuyorum.", True),
    ("Onayınla PROJ-12 kartı oluşturuldu.", False),        # onaydan sonraki cevap
    ("Kullanıcı işlemi onaylamadı; kart açılmadı.", False),
    ("Öncelik kimlikleri: 1 (Highest), 2 (High).", False),
])
def test_approval_claim_detection(text, flagged):
    from langchain_core.messages import AIMessage

    from modules.harness.services.answer_checks import response_problem

    assert (response_problem(AIMessage(content=text), limited=False) == "fabricated_approval") is flagged


def test_approval_request_is_allowed_when_this_run_proposed_one():
    """Bu koşuda gerçekten onaya sunulmuş işlem varsa (kart var) onay istemek sahte değildir."""
    from langchain_core.messages import AIMessage

    from modules.harness.services.answer_checks import AWAITING_APPROVAL, response_problem

    assert response_problem(AIMessage(content=AWAITING_APPROVAL), limited=False, proposed=True) is None
    tool_call = AIMessage(content="Onayına sunuyorum.", tool_calls=[{"id": "c1", "name": "mcp_x", "args": {}}])
    assert response_problem(tool_call, limited=False) is None              # metinle birlikte araç çağrısı: gerçek öneri


async def test_problems_reach_metadata_without_content():
    """DG: ajan katmanının yakaladığı sorunlar cevabın tanı bloğunda (neden adı, içerik yok); değerlendirme okur."""
    log = RunLog()
    out = await runner(ScriptedModel(answer("Karttan onayla."), answer("Sprint alanı boş.")), log).handle(
        CALLER, body())
    assert out.body["metadata"]["context"]["problems"] == ["fabricated_approval"]
    clean = await runner(ScriptedModel(answer("Sprint alanı boş.")), RunLog()).handle(CALLER, body())
    assert "problems" not in clean.body["metadata"]["context"]


def test_agent_client_reads_problems():
    from modules.conversations.adapters.agent_client import _answer

    reply = _answer({"messages": [{"content": "x"}], "hisar": {"context": {"problems": ["fabricated_approval", 3]}}})
    assert reply.problems == ("fabricated_approval",)


@pytest.mark.parametrize("text, flagged", [
    ("Bu verileri bir Excel dosyasına koydum. İşte Excel dosyası:", True),     # e2e, 2026-10-20
    ("Raporu PDF olarak hazırladım.", True),
    ("Tabloyu Excel'e aktardım, aşağıdan indirebilirsin.", True),
    ("Ekte rapor dosyası var.", True),
    ("Here is the Excel file you asked for.", True),
    ("I've created a PDF report with the charts.", True),
    ("Bu verileri Excel'e koyabilirsin.", False),                              # öneri
    ("Yüklediğin Excel dosyasında üç sayfa var: Teklif, Özet, Notlar.", False),  # girdiyi anlatmak
    ("Ekteki dosyayı inceledim; toplam 48.500 USD.", False),
    ("PDF raporu istersen kod çalıştırma açık bir asistanda hazırlayabilirim.", False),
])
def test_pathless_delivery_claim(text, flagged):
    from langchain_core.messages import AIMessage

    from modules.harness.services.answer_checks import response_problem

    assert (response_problem(AIMessage(content=text), limited=False, file_made=False) == "fabricated_file") is flagged
    assert response_problem(AIMessage(content=text), limited=False, file_made=True) != "fabricated_file"   # dosya varsa


async def test_conditional_promise_is_not_retried():
    """AM6: "paylaşın, kontrol edeyim" meşru cevap; yeniden istenmez (ölçüm 2026-11-01: 12 tetiklenmenin 12'si yanlış)."""
    log = RunLog()
    text = "Personel numaranızı paylaşın, hemen kontrol edeyim."
    out = await runner(ScriptedModel(answer(text)), log).handle(CALLER, body())
    assert out.body["choices"][0]["message"]["content"] == text
    assert not any(e.get("k") == "retry" for e in log.records[-1][1].timeline)
