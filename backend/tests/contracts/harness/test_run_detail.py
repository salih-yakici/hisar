"""harness `RunStats.get_run_detail` (ANAYASA §9 sözleşme testi; KAY, ADR-112): aynı test sahte kapsama ve Postgres'e.
Ekran şuna dayanır: ayrıntı aynen döner; satır yoksa nedeni (`state`); başka kurumun koşusu None."""
import json
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from modules.harness.adapters.pg_run_log import PgRunLog
from modules.harness.contract import Channel, RunDetail, RunDetailState
from modules.harness.domain.run_record import RunRecord
from tests.contracts.harness.support import sql, tables

STEPS = [{"id": "c1", "inputs": [{"name": "query", "text": "izin", "state": "full"}],
          "output": {"text": "", "state": "dropped"}}]
OLD, NEW = timedelta(days=8), timedelta(seconds=1)
CASES = {      # ad → (kanal, kayıt açık mıydı, koşunun yaşı, beklenen)
    "written": (Channel.PORTAL, True, OLD, RunDetailState.WRITTEN),
    "failed": (Channel.TASK, True, timedelta(minutes=5), RunDetailState.FAILED),
    "pending": (Channel.PORTAL, True, NEW, RunDetailState.PENDING),
    "off": (Channel.PORTAL, False, NEW, RunDetailState.OFF),
    "expired": (Channel.PORTAL, True, OLD, RunDetailState.EXPIRED),
    "api": (Channel.API, False, NEW, RunDetailState.OUT_OF_SCOPE)}


@pytest.fixture
async def runs(scope):
    slug, ids = f"ayrinti-{uuid4().hex[:8]}", {}
    if scope.fake:
        ids = {name: uuid4() for name in CASES}
        details = {ids[n]: RunDetail(c[3], STEPS if n == "written" else [], n == "written") for n, c in CASES.items()}
        scope.world.run_stats = {scope.acme: {"runs": [{"id": i} for i in ids.values()], "details": details}}
    else:
        for name, (channel, on, age, _) in CASES.items():
            ids[name] = await PgRunLog(scope.sessions).record(scope.acme, RunRecord(
                slug, channel, datetime.now(UTC) - age, 100, "answered", detail_on=on))
        await sql(scope, scope.acme, "INSERT INTO run_details (tenant_id, run_id, steps, truncated) "
                                     "VALUES (:t, :r, CAST(:s AS jsonb), true)", r=ids["written"], s=json.dumps(STEPS))
    yield ids
    if not scope.fake:
        await sql(scope, scope.acme, "DELETE FROM runs WHERE tenant_id = :t AND assistant_slug = :a", a=slug)


async def test_detail_or_the_reason_it_is_missing(scope, runs):
    async with tables(scope, scope.acme) as t:
        found = {name: await t.runs.get_run_detail(run, 7) for name, run in runs.items()}
        assert await t.runs.get_run_detail(uuid4(), 7) is None
    assert {name: d.state for name, d in found.items()} == {name: c[3] for name, c in CASES.items()}
    assert (found["written"].steps, found["written"].truncated) == (STEPS, True)
    assert all(not d.steps for name, d in found.items() if name != "written")
    async with tables(scope, scope.globex) as t:
        assert await t.runs.get_run_detail(runs["written"], 7) is None
