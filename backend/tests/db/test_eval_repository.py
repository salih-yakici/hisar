"""PgEvalRepository (göç 0015): set değiştirme, koşu kopyası, sonuç + sayaçlar, kiracı yalıtımı, FK."""
import pytest
from sqlalchemy.exc import IntegrityError

from hisar_core.db import tenant_session
from portal_api.domain.evaluation import CaseResult, EvalCase, RunActor, RunStatus, Verdict
from portal_api.repositories.evals import PgEvalRepository

ACTOR = RunActor("kc-1", "admin", ("ik",))


def _result(position: int, ok: bool, verdict=Verdict.CORRECT) -> CaseResult:
    return CaseResult(position, None, "S?", "C", False, "Cevap [1]", verdict, "neden", True, None, None, ok,
                      ({"n": 1, "filename": "a.pdf", "heading_path": ["M1"], "page_from": 2},), 1200, 900)


async def test_cases_runs_results_and_isolation(app_sessions, tenants):
    acme, globex = tenants["acme"], tenants["globex"]
    async with tenant_session(app_sessions, acme["tenant"]) as s:
        repo = PgEvalRepository(s, acme["tenant"])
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
        repo = PgEvalRepository(s, globex["tenant"])
        assert await repo.run(run_id) is None and await repo.results(run_id) == []
        assert await repo.cases(acme["assistant"]) == [] and await repo.runs_since(24) == 0
    with pytest.raises(IntegrityError):                                                  # başka kiracının asistanı
        async with tenant_session(app_sessions, globex["tenant"]) as s:
            await PgEvalRepository(s, globex["tenant"]).replace_cases(acme["assistant"], [EvalCase("X?", "y")])
