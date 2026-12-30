"""KAY (ADR-112) HTTP sözleşmesi: GET /usage/runs/{id}/detail — koşunun maskeli ayrıntısı yalnızca
`analytics.run_detail.view` ile; her okuma denetimde (`run.detail_viewed`), denetim yazılamazsa içerik dönmez."""
import logging
import uuid
from dataclasses import replace
from datetime import UTC, datetime

import pytest

from hisar_core.identity import Role
from hisar_core.permissions import Perm, permissions_for_role
from modules.harness.contract import RunDetail, RunDetailState
from tests.contracts.platform.fakes import FakeAudit, claims

from .conftest import sign_in
from .test_assistants_api import _setup
from .test_run_trace_api import _run

SECRET = "kartal projesi bütçesi"
AT = datetime(2026, 10, 11, 9, 1, tzinfo=UTC)
WRITTEN = RunDetail(RunDetailState.WRITTEN, [
    {"id": "c1", "inputs": [{"name": "query", "text": SECRET, "state": "full"}],
     "titles": [{"text": "Bütçe 2026", "state": "cut"}]},
    {"id": "c1/w1", "files": [{"text": "teklif.xlsx", "state": "full"}], "output": {"text": "", "state": "dropped"},
     "message": {"text": "zaman aşımı", "state": "full"}}], truncated=True, created_at=AT)
EMPTY = {"inputs": None, "titles": None, "files": None, "output": None, "message": None}


async def _runs(client, idp, world, *details):
    """Kurumun koşuları (verilen ayrıntılarla) ve içerik iznini taşıyan üye olarak giriş."""
    t = await _setup(client, idp, world)
    runs = [_run("ik-asistani", "answered", n) for n in range(len(details))]
    world.run_stats = {t.id: {"runs": runs, "details": {r["id"]: d for r, d in zip(runs, details, strict=True)}}}
    await _sign_in_with(client, idp, world, t, Perm.RUN_DETAIL_VIEW)
    return t, [f"/usage/runs/{r['id']}/detail" for r in runs], [str(r["id"]) for r in runs]


async def _sign_in_with(client, idp, world, tenant, *perms):
    subject = f"u-kisi-{tenant.slug}"
    user = world.add_user(tenant, subject, role=Role.MEMBER)
    extra = {p.value for p in perms}
    world.users[tenant.id][subject] = replace(user, permissions=permissions_for_role("member") | extra)
    await sign_in(client, idp, claims(subject))


def _views(world):
    return [(t, r, d) for t, a, r, d in world.audit if a == "run.detail_viewed"]


async def test_returns_the_detail_and_records_who_looked(client, idp, world, caplog):
    caplog.set_level(logging.DEBUG)
    t, (url,), (run_id,) = await _runs(client, idp, world, WRITTEN)
    r = await client.get(url)
    assert r.status_code == 200, r.text
    first, second = WRITTEN.steps
    assert r.json() == {"state": "written", "truncated": True, "created_at": "2026-10-11T09:01:00Z",
                        "steps": [{**EMPTY, **first}, {**EMPTY, **second}]}
    assert r.headers["cache-control"] == "private, no-store"
    assert _views(world) == [(t.id, run_id, {"by": "u-kisi-acme"})]                    # koşu kimliği ve bakan; içerik yok
    assert SECRET not in caplog.text


async def test_missing_or_sealed_detail_says_why_without_steps(client, idp, world):
    """Mühürlü ajanda içerik yakalanmaz: satır yazılır, `steps` boştur."""
    sealed = RunDetail(RunDetailState.WRITTEN, [], created_at=AT)
    missing = [RunDetail(s, []) for s in RunDetailState if s is not RunDetailState.WRITTEN]
    _, urls, _ = await _runs(client, idp, world, sealed, *missing)
    for url, expected in zip(urls, (sealed, *missing), strict=True):
        body = (await client.get(url)).json()
        assert (body["state"], body["steps"], body["truncated"]) == (expected.state, [], False)


async def test_only_the_content_permission_opens_it(client, idp, world):
    t, (url,), _ = await _runs(client, idp, world, WRITTEN)
    for perms, status in (((), 403), ((Perm.ANALYTICS_VIEW,), 403), ((Perm.RUN_DETAIL_SETTINGS,), 403),
                          ((Perm.RUN_DETAIL_VIEW,), 200)):
        await _sign_in_with(client, idp, world, t, *perms)
        r = await client.get(url)
        assert r.status_code == status, perms
        assert (SECRET in r.text) is (status == 200), perms
    assert len(_views(world)) == 1


async def test_unknown_or_other_tenants_run_is_404_and_not_recorded(client, idp, world):
    _, (url,), _ = await _runs(client, idp, world, WRITTEN)
    assert (await client.get(f"/usage/runs/{uuid.uuid4()}/detail")).status_code == 404
    assert (await client.get("/usage/runs/bozuk/detail")).status_code == 422
    other = await _setup(client, idp, world, "globex")
    await _sign_in_with(client, idp, world, other, Perm.RUN_DETAIL_VIEW)
    r = await client.get(url)
    assert (r.status_code, r.json()["error"]["code"]) == (404, "not_found")
    assert _views(world) == []


async def test_no_content_when_the_audit_row_cannot_be_written(client, idp, world, monkeypatch):
    _, (url,), _ = await _runs(client, idp, world, WRITTEN)

    async def broken(*_, **__):
        raise RuntimeError("denetim yazılamadı")
    monkeypatch.setattr(FakeAudit, "append", broken)
    with pytest.raises(RuntimeError, match="denetim"):          # istemciye 500; istisna test taşıyıcısından geçer
        await client.get(url)
