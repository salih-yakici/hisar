"""evaluation `Evaluations`: altın set, dosyadan okuma, soru önerisi, koşu, kayıt (ANAYASA §9 sözleşme testi; DZ3 A1).
Gerçek `EvaluationService` (gerçek `RunsAssistantProbe` ve `SpreadsheetCaseImporter` ile) iki bileşimle aynı testten
geçer:
- sahte: `FakeWorld` kapsamı (`FakeEvalStore`, `FakeAssistants`, iş listesi; işler `FakeEvalQueue` görünümünde) ve
  dünyanın pasajları (knowledge `Library`);
- gerçek: `PgTenantScope` (Postgres + RLS; değerlendirme tabloları, studio deposu, kurum kısıtı, denetim; iş kuyruğu
  kaydedici DBOS istemcisiyle aynı işlemde) ve `PgLibrary` (hazır dokümanın parçası).
Model çağrısı iki tarafta portal testlerinin sahte geçitleriyle (`FakeAssistantGateway`; yoklamanın sahte ↔
agent-service karşılaştırması test_probe.py'de). Postgres'te her test kendi iki kurumuyla (support.py).

Kullanıcı tarafı — portalın Değerlendirme ekranı (studio) ve işçideki `EvalRunner` şuna dayanır:
- set bütünüyle değişir: kimliği verilen soru korunur, verilmeyen yeni olur; kurallar kayıtta denetlenir
  (`validation_error` 422, set sınırı `eval_case_limit_reached`); kayıt denetime yazılır (içeriksiz, sayı);
- dosya okunur ama KAYDEDİLMEZ; bilinmeyen biçim `unsupported_eval_file` 415;
- öneri bağlı koleksiyonun pasajlarından, kaynağı pasajdan; var olan / düzenleyicideki soru elenir (kalmazsa
  `eval_suggestion_failed` 502); bağlı hazır doküman yoksa `eval_no_documents` 422;
  düz metin yoksa tablodan da önerir; 40 karakterden kısa parça isteme girmez, hepsi kısaysa `eval_no_text` 422 ve
  model çağrılmaz (SOS);
- koşu başlatılınca kuyruğa girer (aynı işlemde; kurum başına bölümlü); boş set `eval_set_empty` 422, süren koşu
  `eval_run_active` 409, günlük sınır `eval_run_limit_reached` 429, ortamda sürüm yoksa `environment_empty` 409,
  geçersiz hedef / tekrar `validation_error` 422; koşu başlangıçtaki setin anlık görüntüsüyle yürür;
- formdaki taslak "Koruma kapalı" ise (hedef `draft`; KYR sürüm 5) başlatma ayrıca `studio.assistants.manage` ister:
  yoksa `forbidden` 403, koşu açılmaz, denetime ve kuyruğa bir şey girmez; test / üretim hedefinde taslak yok
  sayılır, izin aranmaz;
- koşular en yeni önce; ayrıntı ve iptal yalnızca o asistanın koşusunda (`not_found` 404), biten koşu iptal edilmez;
- karşılaştırma (IAK) biten iki farklı koşuyla: aynı koşu `eval_compare_same_run` 422, bitmemiş koşu
  `eval_run_not_done` 409; olmayan, başka asistanın ve başka kurumun koşusu hangi parametrede olursa olsun aynı
  `not_found` 404; süreye karar verilmez, aynı ayarda (parmak izi) hiç karar verilmez;
- kayıt kipi soruyu bir kez çalıştırır, okunan yanıtlardan senaryo önerir (KAYDETMEZ), araç şemalarını saklar
  (bağlantı ve araç adına göre sıralı);
- izin: görüntüleme / yönetim modül izni (`forbidden` 403); olmayan ya da başka kurumun asistanı `assistant_not_found` 404.
"""
from __future__ import annotations

from types import SimpleNamespace
from uuid import uuid4

import pytest

from apps.portal_api.adapters.evaluation import eval_scope
from hisar_core.archive import bounds_from
from hisar_core.errors import AppError
from hisar_core.identity import Actor, Principal, Role
from hisar_core.limits import Limit
from hisar_core.permissions import Perm
from modules.conversations.contract import ChatAnswer, ChatUsage
from modules.evaluation.adapters.spreadsheet_case_importer import SpreadsheetCaseImporter
from modules.evaluation.contract import (
    EVAL_WORKFLOW,
    CaseResult,
    Criterion,
    Decision,
    EvalCase,
    Evaluations,
    MockSpec,
    RunStatus,
    ToolExpectation,
    UndecidedReason,
    Verdict,
)
from modules.evaluation.services.evaluation_service import EvaluationService
from modules.knowledge.adapters.pg_library import PgLibrary
from modules.studio.adapters.assistant_facts import AssistantFactsAdapter
from modules.studio.contract import Definition, fingerprint
from tests.contracts.conftest import DEFAULTS
from tests.contracts.conversations.fakes import FakeAssistantGateway
from tests.contracts.conversations.support import audit_actions
from tests.contracts.evaluation.fakes import FakeEvalQueue
from tests.contracts.evaluation.support import eval_side, fake_probe, set_passages
from tests.contracts.platform.fakes import FakeApiKeyGateway
from tests.contracts.studio.support import DEF, made

CASES = [EvalCase("Yıllık izin kaç gün?", "On dört gün", ("dört",), "izin"),
         EvalCase("Doğum izni kaç hafta?", refuse=True),
         EvalCase("Fazla mesai ücreti?", "Yüzde elli zamlı", tag="ücret")]


@pytest.fixture(params=["sahte", "postgres"])
async def ev(request, app_engine, owner_engine):
    side = await eval_side(request.param, app_engine, owner_engine)
    gw = FakeAssistantGateway(FakeApiKeyGateway())
    library = side.world if side.fake else PgLibrary(side.sessions)
    svc = EvaluationService(eval_scope(side.scope, AssistantFactsAdapter),
                            SpreadsheetCaseImporter(bounds_from(DEFAULTS)), fake_probe(side, gw), library, "portal-api")
    async with made(side) as m:
        yield SimpleNamespace(side=side, svc=svc, gw=gw, made=m)


async def _fails(call, expected: tuple[str, int]) -> None:
    with pytest.raises(AppError) as e:
        await call
    assert (e.value.code, e.value.status) == expected


async def _limit(side, limit: Limit, value: int) -> None:
    async with side.scope(side.acme) as uow:
        await uow.limits.change(side.acme, limit, value, "kc-ops", "sözleşme testi")


async def test_cases_import_and_access(ev):
    side, m = ev.side, ev.made
    s: Evaluations = ev.svc
    owner, member = side.actor(), side.actor(role=Role.MEMBER)
    a, other = await m.new(), await m.new(side.globex)
    assert await s.cases(owner, a.id) == []
    saved = await s.replace_cases(owner, a.id, CASES)
    assert [(c.question, c.must_include, c.refuse, c.tag) for c in saved] == [
        ("Yıllık izin kaç gün?", ("dört",), False, None), ("Doğum izni kaç hafta?", (), True, None),
        ("Fazla mesai ücreti?", (), False, "ücret")] and all(c.id for c in saved)
    assert await s.cases(owner, a.id) == saved
    after = await s.replace_cases(owner, a.id, [saved[0], EvalCase("Yeni soru?", "x")])
    assert after[0].id == saved[0].id and after[1].id not in {c.id for c in saved} and len(after) == 2
    assert (await audit_actions(side, side.acme)).count("assistant.eval_set_saved") == 2

    await _fails(s.replace_cases(owner, a.id, [EvalCase("Cevapsız?")]), ("validation_error", 422))
    await _limit(side, Limit.EVAL_CASES_PER_ASSISTANT, 1)
    await _fails(s.replace_cases(owner, a.id, CASES), ("eval_case_limit_reached", 422))
    assert len(await s.cases(owner, a.id)) == 2                                          # değişmedi

    csv = "Soru;Beklenen cevap;Cevabı yok\nKaç gün?;14 gün;\nDoğum izni?;;evet\n".encode("utf-8-sig")
    read = await s.import_cases(owner, a.id, "set.csv", csv)
    assert [(c.question, c.expected, c.refuse) for c in read] == [("Kaç gün?", "14 gün", False),
                                                                  ("Doğum izni?", "", True)]
    assert len(await s.cases(owner, a.id)) == 2                                          # kaydedilmedi
    await _fails(s.import_cases(owner, a.id, "x.pdf", b"%PDF"), ("unsupported_eval_file", 415))

    for call in (s.cases(member, a.id), s.replace_cases(member, a.id, CASES), s.runs(member, a.id),
                 s.import_cases(member, a.id, "set.csv", csv), s.mock_tools(member, a.id)):
        await _fails(call, ("forbidden", 403))
    for missing in (other.id, uuid4()):
        for call in (s.cases(owner, missing), s.replace_cases(owner, missing, CASES), s.runs(owner, missing),
                     s.mock_tools(owner, missing), s.start(owner, missing), s.import_cases(owner, missing, "s.csv", csv),
                     s.suggest(owner, missing, []), s.record(owner, missing, "Soru?"),
                     s.detail(owner, missing, uuid4()), s.cancel(owner, missing, uuid4())):
            await _fails(call, ("assistant_not_found", 404))


async def test_start_runs_detail_cancel(ev):
    side, m = ev.side, ev.made
    s: Evaluations = ev.svc
    owner = side.actor()
    a, b = await m.new(publish=True), await m.new()
    await _fails(s.start(owner, a.id), ("eval_set_empty", 422))
    await s.replace_cases(owner, a.id, CASES)
    await s.replace_cases(owner, b.id, CASES[:1])
    await _fails(s.start(owner, a.id, target="canli"), ("validation_error", 422))
    await _fails(s.start(owner, b.id, target="test"), ("environment_empty", 409))
    await _fails(s.start(owner, b.id, target="production"), ("environment_empty", 409))
    await _fails(s.start(owner, a.id, repeats=6), ("validation_error", 422))         # EVAL_REPEATS_MAX 5
    await _fails(s.start(owner, a.id, repeats=0), ("validation_error", 422))

    run = await s.start(owner, a.id, target="production", repeats=2)
    assert (run.status, run.total, run.target, run.version, run.repeats) == (RunStatus.QUEUED, 6, "production", 1, 2)
    assert (run.actor.subject, run.actor.role, run.draft) == ("kc-acme", "owner", None)
    assert side.queued(EVAL_WORKFLOW) == [(str(side.acme), str(run.id))]
    if side.fake:
        assert FakeEvalQueue(side.world).jobs == [(side.acme, run.id)]
    assert "assistant.eval_started" in await audit_actions(side, side.acme)
    await _fails(s.start(owner, a.id), ("eval_run_active", 409))

    await s.replace_cases(owner, a.id, CASES[:1])                     # koşu başlangıçtaki setle yürür
    async with side.scope(side.acme) as uow:
        assert [c.question for c in await uow.evals.run_cases(run.id)] == [c.question for c in CASES]
        assert (await uow.evals.latest_done(a.id)) is None

    draft = (Definition("strong", "Taslak", ()), [side.collection])
    second = await s.start(owner, b.id, draft=draft)
    assert second.draft == {"definition": draft[0].to_dict(), "collection_ids": [str(side.collection)]}
    assert (second.target, second.version) == ("draft", None)

    detail = await s.detail(owner, a.id, run.id)
    assert (detail.run.id, detail.results) == (run.id, [])
    await _fails(s.detail(owner, b.id, run.id), ("not_found", 404))                   # başka asistanın koşusu
    await _fails(s.cancel(owner, b.id, run.id), ("not_found", 404))
    cancelled = await s.cancel(owner, a.id, run.id)
    assert cancelled.status is RunStatus.CANCELLED and cancelled.finished_at is not None
    assert (await s.cancel(owner, a.id, run.id)).status is RunStatus.CANCELLED

    third = await s.start(owner, a.id)                                 # iptalden sonra yeniden başlar
    assert [r.id for r in await s.runs(owner, a.id)] == [third.id, run.id]           # en yeni önce
    async with side.scope(side.acme) as uow:
        await uow.evals.set_status(third.id, RunStatus.DONE)
    assert (await s.cancel(owner, a.id, third.id)).status is RunStatus.DONE           # biten koşu iptal edilmez
    async with side.scope(side.acme) as uow:
        assert (await uow.evals.latest_done(a.id)).fingerprint == fingerprint(DEF, ())    # kayıtlı taslağın izi
        matching = await uow.evals.latest_done_matching(a.id, fingerprint(DEF, ()))      # görev kapısının araması
        assert matching is not None and matching.status == RunStatus.DONE
        assert await uow.evals.latest_done_matching(a.id, "başka") is None

    await _limit(side, Limit.EVAL_RUNS_PER_DAY, 3)
    await _fails(s.start(owner, a.id), ("eval_run_limit_reached", 429))
    assert [r.id for r in await s.runs(owner, b.id)] == [second.id]


async def _finished(ev, tenant, assistant, *, ok: bool, draft=None):
    """Biten koşu: her soruda bütün kesin kontroller geçti ya da kaldı."""
    run = await ev.svc.start(ev.side.actor(tenant), assistant.id, draft=draft)
    async with ev.side.scope(tenant) as uow:
        for i, c in enumerate(await uow.evals.run_cases(run.id)):
            await uow.evals.add_result(run.id, CaseResult(
                i, c.id, c.question, c.expected, c.refuse, "cevap", Verdict.CORRECT if ok else Verdict.INCORRECT, "",
                ok, None, None, ok, duration_ms=1000, tokens=500))
        await uow.evals.set_status(run.id, RunStatus.DONE)
    return run


async def test_compare_two_finished_runs(ev):
    side, m = ev.side, ev.made
    s: Evaluations = ev.svc
    owner = side.actor()
    a, b, foreign = await m.new(), await m.new(), await m.new(side.globex)
    cases = [EvalCase(f"Soru {i}?", "x", ("ifade",), mocks=(MockSpec("crm", "yanıt", {"q": "Ada"}),))
             for i in range(8)]
    for tenant, assistant in ((side.acme, a), (side.acme, b), (side.globex, foreign)):
        await s.replace_cases(side.actor(tenant), assistant.id, cases)
    old = await _finished(ev, side.acme, a, ok=False)
    again = await _finished(ev, side.acme, a, ok=True)
    new = await _finished(ev, side.acme, a, ok=True, draft=(Definition("strong", "Başka", ()), []))
    others = [await _finished(ev, side.acme, b, ok=True), await _finished(ev, side.globex, foreign, ok=True)]

    c = await s.compare(owner, a.id, old.id, new.id)
    rows = {r.criterion: r for r in c.criteria}
    assert (c.same_settings, c.side_by_side, c.repeats, len(c.questions)) == (False, False, 1, 8)
    assert (rows[Criterion.CHECKS].decision, rows[Criterion.CHECKS].other_higher) == (Decision.BETTER, 8)
    assert rows[Criterion.DURATION].reason is UndecidedReason.DIFFERENT_TIMES
    same = await s.compare(owner, a.id, old.id, again.id)
    assert same.same_settings and {r.decision for r in same.criteria} == {Decision.NOT_DECIDED}

    active = await s.start(owner, a.id)
    for x, y in ((old.id, active.id), (active.id, old.id)):
        await _fails(s.compare(owner, a.id, x, y), ("eval_run_not_done", 409))
    await _fails(s.compare(owner, a.id, old.id, old.id), ("eval_compare_same_run", 422))
    for missing in (*(r.id for r in others), uuid4()):                # başka asistan, başka kurum, olmayan
        for x, y in ((old.id, missing), (missing, old.id), (missing, missing)):
            await _fails(s.compare(owner, a.id, x, y), ("not_found", 404))
    await _fails(s.compare(side.actor(role=Role.MEMBER), a.id, old.id, new.id), ("forbidden", 403))
    await _fails(s.compare(owner, foreign.id, old.id, new.id), ("assistant_not_found", 404))


async def test_start_guard_off_draft_requires_assistant_permission(ev):
    side, m = ev.side, ev.made
    s: Evaluations = ev.svc
    owner = side.actor()

    def person(*perms: Perm) -> Principal:     # ayırt edici izin kümesi: varsayılan rollerde ikisi hep birlikte
        return Principal(side.acme, Actor.USER, "kc-acme", Role.MEMBER,
                         permissions=frozenset(p.value for p in (Perm.EVALUATION_MANAGE, Perm.CHAT_USE,
                                                                 Perm.CHAT_DRAFT, *perms)))

    async def stop(run) -> None:
        await s.cancel(owner, a.id, run.id)

    evaluator, editor = person(), person(Perm.ASSISTANTS_MANAGE)
    off = (Definition("strong", "Taslak", (), guard_enabled=False), [])
    on = (Definition("strong", "Taslak", ()), [])
    a = await m.new(publish=True)                              # test ve üretim etiketi v1; kullanır listesi boş
    await s.replace_cases(owner, a.id, CASES[:1])
    audited, queued = await audit_actions(side, side.acme), side.queued(EVAL_WORKFLOW)
    for call in (s.start(evaluator, a.id, draft=off), s.start(evaluator, a.id, draft=off, target="draft")):
        await _fails(call, ("forbidden", 403))
    assert await s.runs(owner, a.id) == []                                            # koşu açılmadı
    assert await audit_actions(side, side.acme) == audited                            # eval_started yazılmadı
    assert side.queued(EVAL_WORKFLOW) == queued                                       # kuyruğa iş girmedi

    for target in ("test", "production"):                      # ortam hedefinde taslak yok sayılır: izin aranmaz
        run = await s.start(evaluator, a.id, draft=off, target=target)
        assert (run.target, run.version, run.draft) == (target, 1, None)
        await stop(run)
    run = await s.start(evaluator, a.id, draft=on)                                    # açık taslak: bugünkü gibi
    assert run.draft is not None and "guard_enabled" not in run.draft["definition"]
    await stop(run)
    run = await s.start(editor, a.id, draft=off)                                      # asistan izniyle geçer
    assert run.draft is not None and run.draft["definition"]["guard_enabled"] is False
    assert (await audit_actions(side, side.acme)).count("assistant.eval_started") == audited.count(
        "assistant.eval_started") + 4


async def test_suggest(ev):
    side, m, gw = ev.side, ev.made, ev.gw
    s: Evaluations = ev.svc
    owner = side.actor()
    a, bare = await m.new(), await m.new()
    async with side.scope(side.acme) as uow:
        await uow.assistants.set_collections(a.id, (side.collection,))
    (case,) = await s.suggest(owner, a.id, [])
    assert (case.question, case.expected, case.must_include, case.source) == (
        "Yıllık izin kaç gün?", "On dört iş günü.", ("on dört",), "Madde 2")       # uydurma ifade atıldı
    system, prompt = gw.calls[-1]["system"], gw.calls[-1]["messages"][-1].content
    assert system.startswith("Bir kurum asistanını değerlendirmek") and "on dört iş gününden" in prompt
    assert gw.calls[-1]["temperature"] == 0.3
    await _fails(s.suggest(owner, a.id, ["yıllık İZİN kaç gün?"]), ("eval_suggestion_failed", 502))
    await s.replace_cases(owner, a.id, [EvalCase("Yıllık izin kaç gün?", "x")])
    await _fails(s.suggest(owner, a.id, []), ("eval_suggestion_failed", 502))          # kayıtlı soru da elenir
    await _fails(s.suggest(owner, bare.id, []), ("eval_no_documents", 422))
    await _fails(s.suggest(side.actor(role=Role.MEMBER), a.id, []), ("forbidden", 403))


TABLE = ("Yıllık izin", "tablo.md", "| Kıdem | İzin süresi |\n| --- | --- |\n| 1-5 yıl | on dört iş günü |\n" +
         "| 5-15 yıl | yirmi iş günü |\n" * 3)
CODES = ("Kodlar", "kod.md", "| Kod | Ad |")


async def _bound(ev):
    """acme koleksiyonuna bağlı asistan."""
    a = await ev.made.new()
    async with ev.side.scope(ev.side.acme) as uow:
        await uow.assistants.set_collections(a.id, (ev.side.collection,))
    return a


async def test_suggest_from_table_skips_short_passages(ev):
    """SOS Kabul 1: yalnızca tablolu belgeden öneri; başka dokümanın 40 karakterden kısa parçası isteme girmez."""
    side, gw = ev.side, ev.gw
    s: Evaluations = ev.svc
    owner, a = side.actor(), await _bound(ev)
    await set_passages(side, [CODES, TABLE])
    (case,) = await s.suggest(owner, a.id, [])
    assert (case.question, case.must_include, case.source) == ("Yıllık izin kaç gün?", ("on dört",), "Yıllık izin")
    prompt = gw.calls[-1]["messages"][-1].content
    assert "| Kıdem | İzin süresi |" in prompt and "| Kod | Ad |" not in prompt and "\n\n1 pasaj var" in prompt


async def test_suggest_needs_enough_text(ev):
    """SOS Kabul 3: yetecek metin yoksa ve hazır belge yoksa iki ayrı hata, ikisinde de model çağrılmaz."""
    side, gw = ev.side, ev.gw
    s: Evaluations = ev.svc
    owner, a = side.actor(), await _bound(ev)
    short, enough = ("Sınır altı", "alt.md", "a" * 39), ("Sınırda", "sinir.md", "b" * 40)
    calls = len(gw.calls)
    await set_passages(side, [CODES, short])
    await _fails(s.suggest(owner, a.id, []), ("eval_no_text", 422))
    await set_passages(side, [TABLE], ready=False)
    await _fails(s.suggest(owner, a.id, []), ("eval_no_documents", 422))
    assert len(gw.calls) == calls                                                     # model çağrılmadı

    await set_passages(side, [short, enough])
    gw.suggest_replies = ['[{"passage": 1, "question": "Sınır nedir?", "answer": "Kırk."}]']
    assert [c.source for c in await s.suggest(owner, a.id, [])] == ["Sınırda"]        # tam 40 karakter yeter


async def test_record_and_mock_tools(ev):
    side, m, gw = ev.side, ev.made, ev.gw
    s: Evaluations = ev.svc
    owner = side.actor()
    a = await m.new()
    schema = {"type": "object", "properties": {"q": {"type": "string"}}}
    recorded = ({"connection": "crm", "tool": "find_customer", "arguments": {"q": "Ada"}, "response": '{"id": 7}',
                 "description": "Müşteri bulur", "input_schema": schema},
                {"connection": "billing", "tool": "invoices", "arguments": {"limit": 2}, "response": "[]"})
    gw.next_answers = [ChatAnswer("Ada'nın kaydı bulundu.", (), (), ChatUsage(100, 10), recorded=recorded)]
    rec = await s.record(owner, a.id, "  Ada   kimdir? ")
    assert (rec.answer, rec.truncated) == ("Ada'nın kaydı bulundu.", False)
    assert rec.case.question == "Ada kimdir?"
    assert rec.case.expect_tools == (ToolExpectation("find_customer", {"q": "Ada"}),
                                     ToolExpectation("invoices", {"limit": "sayı:=2"}))
    assert [(x.tool, x.response) for x in rec.case.mocks] == [("find_customer", '{"id": 7}'), ("invoices", "[]")]
    meta = gw.calls[-1]["metadata"]
    assert (meta["hisar_channel"], meta["hisar_record"]) == ("eval", True)
    assert await s.cases(owner, a.id) == []                                        # senaryo kaydedilmedi
    tools = await s.mock_tools(owner, a.id)
    assert [(t["connection"], t["tool"], t["description"], t["input_schema"]) for t in tools] == [
        ("billing", "invoices", "", {"type": "object"}), ("crm", "find_customer", "Müşteri bulur", schema)]
    assert all(t["recorded_at"] is not None for t in tools)
    assert "assistant.eval_recorded" in await audit_actions(side, side.acme)
    await _fails(s.record(owner, a.id, "   "), ("validation_error", 422))
    await _fails(s.mock_tools(side.actor(side.globex), a.id), ("assistant_not_found", 404))
