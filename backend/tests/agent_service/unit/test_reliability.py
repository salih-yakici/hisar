"""ADR-050: güvenilirlik — boş cevap ve geçersiz araç argümanı aynı turda yeniden istenir, tükenince yedek rol,
kurtarılamazsa sessiz "tamamlandı" yerine `empty_answer`; koşu izi içeriksiz (araç adı, süre, sonuç)."""
import pytest

from hisar_core.errors import AppError
from modules.harness.domain import assistant as assistants
from modules.harness.services.agent_runner import AgentRunner, ConcurrencyGate
from tests.agent_service.unit.test_agent_runner import (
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
                       Library(), ConcurrencyGate(), Store(), run_log=log, model_fallback=fallback_name)


@pytest.fixture(autouse=True)
def builtin(monkeypatch):
    monkeypatch.setitem(assistants.BUILTIN_ASSISTANTS, "dokuman-asistani", assistants.DOCUMENT_ASSISTANT)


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


async def test_stream_never_started_releases_gate_after_grace(monkeypatch):
    """ADR-050: akış hiç başlatılmazsa (istek kesildi) kapı slotu süreyle bırakılır; başlarsa bir kez bırakılır."""
    import asyncio

    from modules.harness.services import agent_runner as mod
    from modules.harness.services.agent_runner import ConcurrencyGate, GateLease
    from tests.agent_service.unit.test_agent_runner import TENANT

    gate = ConcurrencyGate()
    assert await gate.try_enter(TENANT, 1)
    lease = GateLease(gate, TENANT, 0.01)
    await asyncio.sleep(0.05)
    assert await gate.try_enter(TENANT, 1)                               # bırakıldı
    lease2 = GateLease(gate, TENANT, 0.01)
    lease2.started()
    await asyncio.sleep(0.05)
    assert not await gate.try_enter(TENANT, 1)                           # başladı: süreyle bırakılmaz
    await lease2.release()
    await lease2.release()                                               # ikinci bırakış aynı görev, etkisiz
    assert await gate.try_enter(TENANT, 1) and not await gate.try_enter(TENANT, 1)
    assert lease is not None and mod.STREAM_START_GRACE_S == 30


async def test_release_survives_cancellation_of_the_request():
    """ADR-050: istek iptal edilip `finally` içindeki await'ler de iptal edilse bırakma tamamlanır."""
    import asyncio

    from modules.harness.services.agent_runner import GateLease
    from tests.agent_service.unit.test_agent_runner import TENANT

    class SlowGate:
        def __init__(self):
            self.left = 0

        async def leave(self, tenant_id):
            await asyncio.sleep(0.02)                    # Redis gidiş-dönüşü
            self.left += 1

    gate = SlowGate()

    async def request():
        try:
            await asyncio.sleep(10)
        finally:
            GateLease(gate, TENANT).release()
            await asyncio.sleep(10)                      # iptal edilmiş kapsamda kalan await'ler de kesilir
    task = asyncio.create_task(request())
    await asyncio.sleep(0.01)
    task.cancel()
    await asyncio.sleep(0.05)
    task.cancel()
    await asyncio.sleep(0.05)
    assert gate.left == 1


FAKE_LINK = "Excel dosyasını hazırladım: [İndir](cikti/buyume_orani.xlsx)"


async def test_fabricated_file_link_is_retried_then_honest_message():
    """SB: model aracı çağırmadan dosya bağlantısı yazarsa yeniden istenir; denemeler tükenirse sahte bağlantı yerine
    dürüst ileti gider (canlıda yerel modelde görüldü, 2026-10-16)."""
    from modules.harness.services.harness import FILE_NOT_PRODUCED

    log = RunLog()
    out = await runner(ScriptedModel(answer(FAKE_LINK), answer("Büyüme %10.")), log).handle(CALLER, body())
    assert out.body["choices"][0]["message"]["content"] == "Büyüme %10."
    assert any(e.get("reason") == "fabricated_file" for e in log.records[-1][1].timeline)

    out = await runner(ScriptedModel(*[answer(FAKE_LINK)] * 4), log, retries=2).handle(CALLER, body())
    content = out.body["choices"][0]["message"]["content"]
    assert content == FILE_NOT_PRODUCED and "cikti/" not in content
    assert log.records[-1][1].fallback_used                                        # yedek model de denendi


def test_file_link_after_successful_code_step_is_allowed():
    from langchain_core.messages import AIMessage, ToolMessage

    from modules.harness.services.harness import produced_file, response_problem

    reply = AIMessage(content=FAKE_LINK)
    ok = ToolMessage(content="tamam", name="kod_calistir", tool_call_id="c1")
    failed = ToolMessage(content="hata", name="kod_calistir", tool_call_id="c2", status="error")
    search = ToolMessage(content="x", name="search_documents", tool_call_id="c3")
    assert response_problem(reply, False, produced_file([failed, ok])) is None
    assert response_problem(reply, False, produced_file([failed, search])) == "fabricated_file"
    assert response_problem(reply, True, produced_file([])) == "fabricated_file"   # tur sınırında da
    code_in_answer = AIMessage(content="```python\ndf.to_excel('cikti/b.xlsx')\n```\nBu kod çalıştırılacak.")
    assert response_problem(code_in_answer, False, produced_file([])) == "fabricated_file"   # aracı çağırmadan kod
    plain_code = AIMessage(content="```python\nprint(6*7)\n```")
    assert response_problem(plain_code, False, produced_file([])) is None          # kod yazdırmak serbest
    external = AIMessage(content="Kaynak: [rapor](https://ornek.com/rapor.pdf)")
    assert response_problem(external, False, produced_file([])) is None            # dış bağlantı serbest


async def test_fabricated_approval_is_retried_then_honest_message():
    """Model aracı çağırmadan sistemin onay cümlesini (geçmişten) yazarsa yeniden istenir; denemeler tükenirse sahte
    "onay bekliyor" yerine dürüst ileti gider — kart olmadan onay istenmez (sunucu, Jira asistanı, 2026-10-18)."""
    from modules.harness.services.harness import APPROVAL_NOT_PROPOSED, AWAITING_APPROVAL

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

    from modules.harness.services.harness import response_problem

    assert (response_problem(AIMessage(content=text), False) == "fabricated_approval") is flagged


def test_approval_request_is_allowed_when_this_run_proposed_one():
    """Bu koşuda gerçekten onaya sunulmuş işlem varsa (kart var) onay istemek sahte değildir."""
    from langchain_core.messages import AIMessage

    from modules.harness.services.harness import AWAITING_APPROVAL, response_problem

    assert response_problem(AIMessage(content=AWAITING_APPROVAL), False, proposed=True) is None
    tool_call = AIMessage(content="Onayına sunuyorum.", tool_calls=[{"id": "c1", "name": "mcp_x", "args": {}}])
    assert response_problem(tool_call, False) is None              # metinle birlikte araç çağrısı: gerçek öneri


@pytest.mark.parametrize("text, flagged", [
    ('SCRUM-6\'yı aktif sprint "SCRUM Sprint 0" (ID: 2) içine taşıyorum.', True),
    ("Sprint alanının doğru formatını bulmak için önce SCRUM-6'nın mevcut sprint alanını kontrol edeyim.", True),
    ("Sprint alanı şu an boş. Şimdi aktif sprinte eklemek için doğru formatı deniyorum.", True),
    ("Şimdi kaydı güncelleyeceğim.", True),
    ("Kontrol ediyorum.", True),
    ("Anlıyorum.", False),
    ("Bunun yerine Jira arayüzünden eklemeni öneriyorum.", False),
    ("Yardımcı olabildiysem ne mutlu, teşekkür ederim.", False),
    ("Hangi sprinte taşıyayım?", False),                       # soru: kullanıcıya dönmek doğru
    ("SCRUM-6 sprinte eklendi.", False),
    ("x " * 300 + "deniyorum.", False),                        # uzun cevap: ilan değil
])
def test_announced_action_detection(text, flagged):
    from langchain_core.messages import AIMessage

    from modules.harness.services.harness import response_problem

    assert (response_problem(AIMessage(content=text), False, can_act=True) == "announced_action") is flagged


def test_announcement_without_tools_is_not_retried():
    """Araç verilmemişse (tur sınırı, araçsız asistan) ilan sorun sayılmaz: yapabileceği bir şey yok."""
    from langchain_core.messages import AIMessage

    from modules.harness.services.harness import response_problem

    assert response_problem(AIMessage(content="Kontrol edeyim."), False, can_act=False) is None


async def test_announced_action_is_retried_and_kept_when_exhausted():
    """İlan edip aracı çağırmayan cevap yeniden istenir; denemeler tükenirse metin olduğu gibi kalır."""
    log = RunLog()
    out = await runner(ScriptedModel(answer("Kontrol edeyim."), answer("Sprint alanı boş.")), log).handle(
        CALLER, body())
    assert out.body["choices"][0]["message"]["content"] == "Sprint alanı boş."
    assert any(e.get("reason") == "announced_action" for e in log.records[-1][1].timeline)


async def test_problems_reach_metadata_without_content():
    """DG: ajan katmanının yakaladığı sorunlar cevabın tanı bloğunda (neden adı, içerik yok); değerlendirme okur."""
    log = RunLog()
    out = await runner(ScriptedModel(answer("Kontrol edeyim."), answer("Sprint alanı boş.")), log).handle(
        CALLER, body())
    assert out.body["metadata"]["context"]["problems"] == ["announced_action"]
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

    from modules.harness.services.harness import response_problem

    assert (response_problem(AIMessage(content=text), False, file_made=False) == "fabricated_file") is flagged
    assert response_problem(AIMessage(content=text), False, file_made=True) != "fabricated_file"   # dosya varsa
