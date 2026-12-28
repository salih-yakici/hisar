"""evaluation `EvalRecords` (ANAYASA §9 sözleşme testi; H19). Aynı testler sahteye ve Postgres uygulamasına.

Tüketiciler (studio yayın kapısı, içgörü, geri bildirim adayı, bağımlılık uyarısı) şuna dayanır:
- `latest_done` yalnızca biten koşunun skorunu (geçen / toplam, yüzde) ve koştuğu taslağın parmak izini verir; kuyrukta
  ya da çalışan koşu sayılmaz; başka kiracının sonucu görünmez;
- `scored_runs` kayıtlı taslak ya da sürümle biten koşuları verir (en yeni önce); form denemesi, taban kol ve bitmemiş
  koşu sınırdan yemez;
- `add_case` soruyu doğrulayıp sete ekler; aynı soru (büyük / küçük harf, Türkçe İ / ı dahil) `eval_case_duplicate`,
  set sınırı `eval_case_limit_reached`;
- başka kiracının seti ve kayıtlı araç şemaları görünmez.
"""
from contextlib import asynccontextmanager
from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session
from hisar_core.errors import AppError
from modules.evaluation.adapters.pg_evals import PgEvalStore
from modules.evaluation.contract import CaseResult, EvalCase, RunActor, RunStatus, Verdict
from tests.contracts.evaluation.fakes import EvalWorld, FakeEvalStore
from tests.fixtures.db import _seed_tenant

ACTOR = RunActor("kc-1", "admin", ())


@pytest.fixture(params=["sahte", "postgres"])
async def world(request, app_sessions, owner_engine):
    """→ (kapsam(tenant) → EvalRecords, A kiracısı, B kiracısı, A'nın asistanı). Postgres'te her test kendi iki
    kiracısıyla (paylaşılan kiracıların koşu sayaçları — günlük sınır, etkin koşu — etkilenmesin)."""
    if request.param == "sahte":
        acme, globex = uuid4(), uuid4()
        state = EvalWorld()

        @asynccontextmanager
        async def fake(tenant):
            yield FakeEvalStore(state, tenant)
        yield fake, acme, globex, uuid4()
        return

    owner = async_sessionmaker(owner_engine)
    a = await _seed_tenant(owner, f"deger-{uuid4().hex[:8]}")
    b = await _seed_tenant(owner, f"deger-{uuid4().hex[:8]}")

    @asynccontextmanager
    async def pg(tenant):
        async with tenant_session(app_sessions, tenant) as s:
            yield PgEvalStore(s, tenant)
    yield pg, a["tenant"], b["tenant"], a["assistant"]


def _result(position: int, ok: bool) -> CaseResult:
    return CaseResult(position, None, "S?", "C", False, "Cevap", Verdict.CORRECT if ok else Verdict.INCORRECT, "",
                      None, None, None, ok)


async def _done_run(records, assistant, fingerprint: str, passed: int, total: int):
    cases = [EvalCase(f"Soru {i}?", "x") for i in range(total)]
    run_id = await records.create_run(assistant, ACTOR, cases, None, fingerprint)
    for i in range(total):
        await records.add_result(run_id, _result(i, i < passed))
    await records.set_status(run_id, RunStatus.DONE)
    return run_id


async def test_latest_done_is_last_finished_run_and_tenant_only(world):
    scope, acme, globex, assistant = world
    async with scope(acme) as r:
        assert await r.latest_done(assistant) is None
        await _done_run(r, assistant, "iz-1", 1, 4)
        await r.create_run(assistant, ACTOR, [EvalCase("Bekleyen?", "x")], None, "iz-kuyruk")   # sayılmaz
    async with scope(acme) as r:
        last = await r.latest_done(assistant)
    assert (last.score, last.fingerprint) == (25, "iz-1") and last.finished_at is not None
    async with scope(acme) as r:
        await _done_run(r, assistant, "iz-2", 2, 3)
    async with scope(acme) as r:
        assert ((await r.latest_done(assistant)).score, (await r.latest_done(assistant)).fingerprint) == (67, "iz-2")
    async with scope(globex) as r:
        assert await r.latest_done(assistant) is None                                    # çapraz kiracı
        assert await r.scored_runs(assistant, 10) == []


async def test_runs_newest_first_and_limited(world):
    scope, acme, _globex, assistant = world
    ids = []
    for _ in range(3):
        async with scope(acme) as r:
            ids.append(await r.create_run(assistant, ACTOR, [EvalCase("S?", "x")], None))
    async with scope(acme) as r:
        assert [run.id for run in await r.runs(assistant, 2)] == [ids[2], ids[1]]


async def test_scored_runs_are_filtered_before_the_limit(world):
    scope, acme, _globex, assistant = world
    cases, form = [EvalCase("S?", "x")], {"definition": {}, "collection_ids": []}

    async def ended(status: RunStatus, draft=None, **kw):
        async with scope(acme) as r:                       # her koşu kendi işleminde: sıra created_at'e göre
            run_id = await r.create_run(assistant, ACTOR, cases, draft, **kw)
            await r.set_status(run_id, status)
            return run_id
    saved = await ended(RunStatus.DONE)
    version = await ended(RunStatus.DONE, target="production", version=1)
    for _ in range(6):                                     # karşılaştırma: formun kolu + taban sürüm
        compared = await ended(RunStatus.DONE, form)
        await ended(RunStatus.DONE, target="production", version=1, base_for_run_id=compared)
    await ended(RunStatus.DONE, form)                      # tek başına form denemesi
    await ended(RunStatus.CANCELLED)
    async with scope(acme) as r:
        await r.create_run(assistant, ACTOR, cases, None)  # kuyrukta
    async with scope(acme) as r:
        assert [x.id for x in await r.scored_runs(assistant, 5)] == [version, saved]
        assert [x.id for x in await r.scored_runs(assistant, 1)] == [version]


async def test_add_case_validates_rejects_duplicates_and_limit(world):
    scope, acme, globex, assistant = world
    async with scope(acme) as r:
        assert [c.question for c in await r.add_case(assistant, EvalCase("İzin kaç gün?", "14"), 3)] \
            == ["İzin kaç gün?"]
        with pytest.raises(AppError) as dup:
            await r.add_case(assistant, EvalCase("izin  KAÇ gün?", "on dört"), 3)
        assert (dup.value.code, dup.value.status) == ("eval_case_duplicate", 409)
        with pytest.raises(AppError) as bad:
            await r.add_case(assistant, EvalCase("Cevapsız?"), 3)                         # beklenen yok
        assert bad.value.code == "validation_error"
        await r.add_case(assistant, EvalCase("İkinci?", "x"), 3)
        await r.add_case(assistant, EvalCase("Üçüncü?", refuse=True), 3)
        with pytest.raises(AppError) as full:
            await r.add_case(assistant, EvalCase("Dördüncü?", "x"), 3)
        assert full.value.code == "eval_case_limit_reached"
        assert [c.question for c in await r.cases(assistant)] == ["İzin kaç gün?", "İkinci?", "Üçüncü?"]
    async with scope(globex) as r:
        assert await r.cases(assistant) == [] and await r.mock_tools(assistant) == []
