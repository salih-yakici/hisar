"""PgEvalStore (göç 0015): set değiştirme, koşu kopyası, sonuç + sayaçlar, kiracı yalıtımı, FK."""
from hisar_core.db import tenant_session
from modules.evaluation.adapters.pg_evals import PgEvalStore
from modules.evaluation.contract import CaseResult, EvalCase, RunActor, RunStatus, Verdict

ACTOR = RunActor("kc-1", "admin", ("ik",))


def _result(position: int, ok: bool, verdict=Verdict.CORRECT) -> CaseResult:
    return CaseResult(position, None, "S?", "C", False, "Cevap [1]", verdict, "neden", True, None, None, ok,
                      ({"n": 1, "filename": "a.pdf", "heading_path": ["M1"], "page_from": 2},), 1200, 900)


async def test_cases_runs_results_and_isolation(app_sessions, tenants):
    acme, globex = tenants["acme"], tenants["globex"]
    async with tenant_session(app_sessions, acme["tenant"]) as s:
        repo = PgEvalStore(s, acme["tenant"])
        await repo.replace_cases(acme["assistant"], [EvalCase("A?", "x", ("x",), "a.pdf"), EvalCase("B?", refuse=True)])
        first = await repo.cases(acme["assistant"])
        await repo.replace_cases(acme["assistant"], [first[1], EvalCase("C?", "y")])     # A silinir, B korunur
        cases = await repo.cases(acme["assistant"])
        assert [c.question for c in cases] == ["B?", "C?"] and cases[0].id == first[1].id
        run_id = await repo.create_run(acme["assistant"], ACTOR, cases, {"definition": {"model": "strong"},
                                                                          "collection_ids": []})
        await repo.replace_cases(acme["assistant"], [])                                 # kopya etkilenmez
        assert [c.question for c in await repo.run_cases(run_id)] == ["B?", "C?"]
        run = await repo.run(run_id)
        assert run.status is RunStatus.QUEUED and run.actor == ACTOR and run.total == 2 and run.draft
        assert (await repo.active_run(acme["assistant"])).id == run_id and await repo.runs_since(24) == 1
        await repo.set_status(run_id, RunStatus.RUNNING)
        await repo.add_result(run_id, _result(0, True))
        await repo.add_result(run_id, _result(0, True))                                  # ikinci kez yazılmaz
        await repo.add_result(run_id, _result(1, False, Verdict.PARTIAL))
        await repo.set_status(run_id, RunStatus.DONE)
        run = await repo.run(run_id)
        assert (run.done, run.passed, run.partial, run.failed) == (2, 1, 1, 0)
        assert run.started_at and run.finished_at and await repo.active_run(acme["assistant"]) is None
        results = await repo.results(run_id)
        assert [r.position for r in results] == [0, 1] and results[0].sources[0]["filename"] == "a.pdf"
    async with tenant_session(app_sessions, globex["tenant"]) as s:
        repo = PgEvalStore(s, globex["tenant"])
        assert await repo.run(run_id) is None and await repo.results(run_id) == []
        assert await repo.cases(acme["assistant"]) == [] and await repo.runs_since(24) == 0
    # Modüller arası FK yok (göç 0054, ANAYASA §2): asistanın varlığı servis katmanında aynı işlemde denetlenir
    # (EvaluationService, `AssistantFacts`); başka kiracının asistanı orada RLS'le görünmez → 404 (API testi).


async def test_passages_only_ready_long_text_of_given_collections(app_engine, app_sessions, tenants):
    """Soru önerisi pasajları knowledge `Library` üzerinden (H19)."""
    from sqlalchemy import text as sql
    from sqlalchemy.ext.asyncio import async_sessionmaker

    from modules.knowledge.adapters.pg_library import PgLibrary

    from .test_search_index import _chunk, _collection
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    cid, did = await _collection(app_engine, acme)
    other_cid, other_did = await _collection(app_engine, acme)
    long = "Yıllık izin on dört iş günüdür. " * 12
    await _chunk(app_engine, acme, cid, did, long, 60, ordinal=1)
    await _chunk(app_engine, acme, cid, did, "kısa", 61, ordinal=2)
    await _chunk(app_engine, acme, cid, did, "| A | B |\n" + long, 62, ordinal=3)
    await _chunk(app_engine, acme, other_cid, other_did, long, 63, ordinal=1)
    library = PgLibrary(app_sessions)
    assert await library.sample_passages(acme, (cid,), 250, 10) == []                    # doküman henüz hazır değil
    async with tenant_session(async_sessionmaker(app_engine), acme) as s:
        await s.execute(sql("UPDATE documents SET status = 'ready' WHERE tenant_id = :t"), {"t": acme})
    found = await library.sample_passages(acme, (cid,), 250, 10)
    assert [p.content for p in found] == [long] and found[0].document_id == did and found[0].filename
    assert await library.sample_passages(globex, (cid,), 250, 10) == []                 # çapraz kiracı


async def test_agent_fields_results_and_mock_tools_roundtrip(app_sessions, tenants):
    """ADR-047: ajan beklentileri, kayıtlı yanıtlar, adımlı sonuç, hedef / sürüm ve araç şemaları gerçek SQL ile."""
    from dataclasses import replace

    from modules.evaluation.contract import MockSpec, ToolExpectation
    acme, globex = tenants["acme"], tenants["globex"]
    case = EvalCase("Jira?", expect_tools=(ToolExpectation("search", {"jql": "re:SCRUM"}, 1, 2),),
                    forbid_tools=("create",), behavior="asks_approval", max_steps=4, max_tokens=900,
                    mocks=(MockSpec("search", "SCRUM-1", {"jql": "SCRUM"}),))
    async with tenant_session(app_sessions, acme["tenant"]) as s:
        repo = PgEvalStore(s, acme["tenant"])
        await repo.replace_cases(acme["assistant"], [case])
        (saved,) = await repo.cases(acme["assistant"])
        assert replace(saved, id=None) == case
        run_id = await repo.create_run(acme["assistant"], ACTOR, [saved], None, None, "production", 1)
        run = await repo.run(run_id)
        assert (run.target, run.version) == ("production", 1)
        assert (await repo.run_cases(run_id))[0].mocks == case.mocks
        result = replace(_result(0, False), steps=({"tool": "mcp:J/search", "arguments": {"jql": "x"}, "ok": True},),
                         tools_ok=False, behavior_ok=True, budget_ok=None, step_count=1, notes=("search çağrılmadı",))
        await repo.add_result(run_id, result)
        (back,) = await repo.results(run_id)
        assert back.steps == result.steps and back.tools_ok is False and back.notes == ("search çağrılmadı",)
        await repo.save_mock_tools(acme["assistant"], [{"connection": "jira", "tool": "search", "description": "d",
                                                        "input_schema": {"type": "object"}}])
        await repo.save_mock_tools(acme["assistant"], [{"connection": "jira", "tool": "search", "description": "yeni",
                                                        "input_schema": {"type": "object"}}])
        tools = [t for t in await repo.mock_tools(acme["assistant"]) if t["connection"] == "jira"]
        assert [(t["tool"], t["description"]) for t in tools] == [("search", "yeni")]
    async with tenant_session(app_sessions, globex["tenant"]) as s:
        assert await PgEvalStore(s, globex["tenant"]).mock_tools(acme["assistant"]) == []


async def test_repeats_attempts_and_unstable_count(app_sessions, tenants):
    """DG (göç 0061): soru × deneme satırı; denemelerinde hem geçen hem kalan soru kararsız sayılır."""
    from dataclasses import replace

    acme = tenants["acme"]
    async with tenant_session(app_sessions, acme["tenant"]) as s:
        repo = PgEvalStore(s, acme["tenant"])
        run_id = await repo.create_run(acme["assistant"], ACTOR, [EvalCase("A?"), EvalCase("B?")], None, repeats=2)
        assert (await repo.run(run_id)).total == 4 and (await repo.run(run_id)).repeats == 2
        await repo.add_result(run_id, _result(0, True))
        await repo.add_result(run_id, replace(_result(0, False), attempt=1, problems=("announced_action",)))
        await repo.add_result(run_id, _result(1, True))
        await repo.add_result(run_id, replace(_result(1, True), attempt=1))
        await repo.add_result(run_id, replace(_result(1, True), attempt=1))                # aynı deneme ikinci kez yok
        run = await repo.run(run_id)
        assert (run.done, run.passed, run.unstable) == (4, 3, 1)                           # A kararsız, B kararlı
        results = await repo.results(run_id)
        assert [(r.position, r.attempt) for r in results] == [(0, 0), (0, 1), (1, 0), (1, 1)]
        assert results[1].problems == ("announced_action",)
        assert (await repo.run(run_id, lock=True)).unstable == 0                           # kilitli okumada sayılmaz
