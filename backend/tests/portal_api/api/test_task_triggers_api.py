"""Görev olay tetikleyicisi (OT O2, ADR-073 eki): imzalı istek ya da gizli adres → olay kaydı + tek seferlik iş.
Doğrulanamayan her istek aynı 401 (görevin varlığı / tetik türü sızmaz); gizli adresi yalnızca yönetici açar."""
import json
import time
import uuid

from hisar_core.identity import Role
from modules.harness.domain.webhook_delivery import sign
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in
from .test_tasks_api import _task, scheduler  # noqa: F401 (fikstür)


def _url(t, task):
    return f"/v1/tasks/{t.id}/{task['id']}/trigger"


async def _signed(client, world, idp, scheduler):  # noqa: F811
    t, _, task = await _task(client, world, idp, scheduler)
    r = await client.post(f"/tasks/{task['id']}/trigger", json={"mode": "signed"}, headers=CSRF)
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["secret"].startswith("whsec_") and out["url"].endswith(_url(t, task))
    world.jobs.clear()
    return t, task, out["secret"]


def _post(client, url, raw: bytes, secret=None, ts=None, **headers):
    if secret:
        headers["X-Hisar-Signature"] = sign(secret, raw, ts)
    return client.post(url, content=raw, headers={"Content-Type": "application/json", **headers})


def _once(world):
    return [j for j in world.jobs if j.workflow == "harness.run_task_once"]


async def test_signed_event_records_body_and_enqueues_once(client, idp, world, scheduler):  # noqa: F811
    t, task, secret = await _signed(client, world, idp, scheduler)
    raw = json.dumps({"issue": "DEV-42", "status": "Done"}).encode()
    r = await _post(client, _url(t, task), raw, secret)
    assert r.status_code == 202, r.text
    event_id = uuid.UUID(r.json()["event_id"])
    (job,) = _once(world)
    assert tuple(map(str, job.args)) == (str(t.id), task["id"], "", str(event_id))            # yalnızca kimlikler (§2)
    assert world.task_events[event_id][2] == {"issue": "DEV-42", "status": "Done"}
    assert any(a == "task.triggered" for tid_, a, _, _ in world.audit if tid_ == t.id)
    assert (await client.get(f"/tasks/{task['id']}")).json()["trigger"] == "signed"


async def test_bad_old_or_missing_signature_is_uniform_401(client, idp, world, scheduler):  # noqa: F811
    t, task, secret = await _signed(client, world, idp, scheduler)
    raw = b'{"a": 1}'
    for r in (await _post(client, _url(t, task), raw, "whsec_baska"),
              await _post(client, _url(t, task), raw, secret, ts=int(time.time()) - 600),
              await _post(client, _url(t, task), raw),
              await _post(client, f"/v1/tasks/{t.id}/{uuid.uuid4()}/trigger", raw, secret),
              await _post(client, _url(t, task) + "/uydurma", raw)):
        assert r.status_code == 401 and r.json()["error"]["code"] == "task_trigger_rejected"
    assert _once(world) == []


async def test_idempotency_key_runs_once(client, idp, world, scheduler):  # noqa: F811
    t, task, secret = await _signed(client, world, idp, scheduler)
    raw = b'{"a": 1}'
    first = await _post(client, _url(t, task), raw, secret, **{"Idempotency-Key": "olay-0001"})
    again = await _post(client, _url(t, task), raw, secret, **{"Idempotency-Key": "olay-0001"})
    assert first.json() == again.json() and len(_once(world)) == 1
    short = await _post(client, _url(t, task), raw, secret, **{"Idempotency-Key": "olay-1"})   # DZ4: 8–200
    assert short.status_code == 422 and short.json()["error"]["code"] == "validation_error"
    assert len(_once(world)) == 1


async def test_paused_size_json_and_rate_limit(client, idp, world, scheduler):  # noqa: F811
    t, task, secret = await _signed(client, world, idp, scheduler)
    big = json.dumps({"x": "a" * 17000}).encode()
    assert (await _post(client, _url(t, task), big, secret)).status_code == 413
    r = await _post(client, _url(t, task), b"not json", secret)
    assert r.status_code == 422
    world.task_triggers_per_hour = 2                                    # geçersiz JSON da sayılır
    assert (await _post(client, _url(t, task), b"{}", secret)).status_code == 202
    r = await _post(client, _url(t, task), b"{}", secret)
    assert r.status_code == 429 and len(_once(world)) == 1
    await client.post(f"/tasks/{task['id']}/pause", headers=CSRF)
    r = await _post(client, _url(t, task), b"{}", secret)
    assert r.status_code == 409 and r.json()["error"]["code"] == "task_paused"


async def test_secret_url_manager_only_and_disable(client, idp, world, scheduler):  # noqa: F811
    t, _, task = await _task(client, world, idp, scheduler)
    r = await client.post(f"/tasks/{task['id']}/trigger", json={"mode": "secret_url"}, headers=CSRF)
    url = r.json()["url"]
    assert r.status_code == 200 and "secret" not in r.json() or r.json()["secret"] is None
    path = url[url.index("/v1/tasks/"):]
    assert (await _post(client, path, b'{"k": 1}')).status_code == 202
    assert (await _post(client, _url(t, task), b'{"k": 1}')).status_code == 401      # imzasız düz adres kapalı
    await client.post(f"/tasks/{task['id']}/trigger", json={"mode": "none"}, headers=CSRF)
    assert (await _post(client, path, b"{}")).status_code == 401

    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    r = await client.post(f"/tasks/{task['id']}/trigger", json={"mode": "secret_url"}, headers=CSRF)
    assert r.status_code == 403
    r = await client.post(f"/tasks/{task['id']}/trigger", json={"mode": "signed"}, headers=CSRF)
    assert r.status_code == 404                                                      # başkasının görevi sızmaz
