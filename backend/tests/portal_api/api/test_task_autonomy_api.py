"""OT O3 (ADR-075) HTTP sözleşmesi: kademe 3'ün kapısı (kural, ölçüm, araç sorusu, kimlik), dört göz isteği (sahibi
ister, başka yönetici onaylar; kendisi onaylayamaz; tek yöneticide açılamaz; hâl değişince geçersiz), formdan kademe 3
seçilemez, tetikte kapı tutmazsa görev kademe 2'ye iner ve koşu yine yapılır."""
import uuid
from dataclasses import replace
from datetime import UTC, datetime, timedelta

from hisar_core.identity import Role
from modules.evaluation.contract import EvalCase, EvalRun, RunActor, RunStatus, ToolExpectation
from modules.harness.services.tasks import TaskFire
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in
from .test_tasks_api import _body, _Keys, _Runs
from .test_tool_rules_api import _ready

TOOL = "izin_talebi_olustur"


async def _setup(client, idp, world, mcp_gw, resolver, identity="user"):
    t, c = await _ready(client, idp, world, mcp_gw, resolver)
    conn_id = uuid.UUID(c["id"])
    tenant, conn = world.mcp[conn_id]
    world.mcp[conn_id] = (tenant, replace(conn, identity_mode=identity))
    r = await client.post("/assistants", json={"name": "İzin görevlisi", "definition": {
        "model": "strong", "system_prompt": "İzin talebi aç.", "tools": [], "mcp": [c["slug"]], "mcp_write": True}},
        headers=CSRF)
    assistant = r.json()
    assert (await client.post(f"/assistants/{assistant['id']}/publish", json={"note": "İlk"},
                              headers=CSRF)).status_code == 200
    r = await client.post("/tasks", json=_body(assistant["id"], level=2), headers=CSRF)
    assert r.status_code == 201, r.text
    rule = {"name": "Kısa izin kendisi", "connection": c["slug"], "tool": TOOL, "effect": "auto", "message": "",
            "conditions": [{"field": "gun", "op": "lte", "value": "3"}]}
    assert (await client.post("/mcp/rules", json=rule, headers=CSRF)).status_code == 201
    return t, assistant, r.json()


def _eval(world, t, assistant, score=100, unstable=0, repeats=3, cases=3, days=1):
    published = world.assistants[uuid.UUID(assistant["id"])][1].published_fingerprint
    questions = [EvalCase(f"Soru {i}", expect_tools=(ToolExpectation(TOOL),)) for i in range(cases)] or \
        [EvalCase("Soru")]
    total = len(questions) * repeats
    run = EvalRun(uuid.uuid4(), uuid.UUID(assistant["id"]), RunStatus.DONE, None, RunActor("u-acme", "owner", ()),
                  total, total, round(total * score / 100), finished_at=datetime.now(UTC) - timedelta(days=days),
                  repeats=repeats, unstable=unstable)
    world.__dict__.setdefault("eval_runs", {})[run.id] = (t.id, run, questions)
    world.__dict__.setdefault("eval_fingerprints", {})[run.id] = published


async def _gate(client, task):
    return (await client.get(f"/tasks/{task['id']}/autonomy")).json()


async def test_gate_lists_each_condition(client, idp, world, mcp_gw, resolver, scheduler):
    t, assistant, task = await _setup(client, idp, world, mcp_gw, resolver)
    gate = await _gate(client, task)
    assert not gate["passed"] and {c["key"]: c["ok"] for c in gate["checks"]} == {
        "rules": True, "eval": False, "cases": False, "identity": True}
    _eval(world, t, assistant, score=90, repeats=1, cases=10)
    eval_row = next(c for c in (await _gate(client, task))["checks"] if c["key"] == "eval")
    assert not eval_row["ok"] and "geçme %90" in eval_row["detail"] and "1 tekrar" in eval_row["detail"]
    _eval(world, t, assistant, cases=2)
    gate = await _gate(client, task)
    assert {c["key"]: c["ok"] for c in gate["checks"]}["cases"] is False
    _eval(world, t, assistant)
    assert (await _gate(client, task))["passed"] is True


async def test_org_identity_blocks(client, idp, world, mcp_gw, resolver, scheduler):
    t, assistant, task = await _setup(client, idp, world, mcp_gw, resolver, identity="tenant")
    _eval(world, t, assistant)
    gate = await _gate(client, task)
    assert not gate["passed"] and not next(c for c in gate["checks"] if c["key"] == "identity")["ok"]


async def test_request_four_eyes_and_apply(client, idp, world, mcp_gw, resolver, scheduler):
    t, assistant, task = await _setup(client, idp, world, mcp_gw, resolver)
    _eval(world, t, assistant)
    body = {**_body(assistant["id"]), "level": 3}
    assert (await client.put(f"/tasks/{task['id']}", json=body, headers=CSRF)).json()["error"]["code"] \
        == "task_autonomy_request"                                                  # formdan seçilmez
    r = await client.post(f"/tasks/{task['id']}/autonomy", json={}, headers=CSRF)
    assert r.json()["error"]["code"] == "four_eyes_needs_two_admins"              # tek yönetici
    world.add_user(t, "u-ikinci", role=Role.ADMIN)
    r = await client.post(f"/tasks/{task['id']}/autonomy", json={"note": "Kısa izinler"}, headers=CSRF)
    assert r.status_code == 202, r.text
    cr = r.json()["change_request"]
    assert cr["kind"] == "task_autonomy" and (await client.get(f"/tasks/{task['id']}")).json()["level"] == 2
    assert (await client.post(f"/change-requests/{cr['id']}/approve", headers=CSRF)).status_code == 403   # kendisi
    await sign_in(client, idp, claims("u-ikinci"))
    r = await client.post(f"/change-requests/{cr['id']}/approve", headers=CSRF)
    assert r.status_code == 200 and r.json()["status"] == "approved"
    assert (await client.get(f"/tasks/{task['id']}")).json()["level"] == 3
    assert any(a == "task.level_raised" for tid_, a, _, _ in world.audit if tid_ == t.id)


async def test_closed_autonomy_request_does_not_raise_the_level(client, idp, world, mcp_gw, resolver, scheduler,
                                                               monkeypatch):
    """Karar kademeyle aynı işlemde (CY2 K6): istek arada reddedildiyse kademe değişmez."""
    from modules.harness.services.task_autonomy import TaskAutonomyService
    t, assistant, task = await _setup(client, idp, world, mcp_gw, resolver)
    _eval(world, t, assistant)
    world.add_user(t, "u-ikinci", role=Role.ADMIN)
    r = await client.post(f"/tasks/{task['id']}/autonomy", json={}, headers=CSRF)
    cr, apply = r.json()["change_request"], TaskAutonomyService.apply

    async def late(self, actor, request):
        async with self._scope(actor.tenant_id) as uow:
            await uow.approvals.decide(request.id, "rejected", "u-baska", "olmaz")
        await apply(self, actor, request)
    monkeypatch.setattr(TaskAutonomyService, "apply", late)
    await sign_in(client, idp, claims("u-ikinci"))
    r = await client.post(f"/change-requests/{cr['id']}/approve", headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "change_request_closed")
    assert not any(a == "task.level_raised" for tid_, a, _, _ in world.audit if tid_ == t.id)


async def test_request_goes_stale_when_task_changes(client, idp, world, mcp_gw, resolver, scheduler):
    t, assistant, task = await _setup(client, idp, world, mcp_gw, resolver)
    _eval(world, t, assistant)
    world.add_user(t, "u-ikinci", role=Role.ADMIN)
    cr = (await client.post(f"/tasks/{task['id']}/autonomy", json={}, headers=CSRF)).json()["change_request"]
    changed = {**_body(assistant["id"], level=2), "instructions": "Başka bir şey yap."}
    assert (await client.put(f"/tasks/{task['id']}", json=changed, headers=CSRF)).status_code == 200
    await sign_in(client, idp, claims("u-ikinci"))
    r = await client.post(f"/change-requests/{cr['id']}/approve", headers=CSRF)
    assert r.json()["error"]["code"] == "change_request_stale"
    await sign_in(client, idp, claims("u-acme"))
    assert (await client.get(f"/tasks/{task['id']}")).json()["level"] == 2


async def test_fire_lowers_when_gate_fails_and_still_runs(client, idp, world, mcp_gw, resolver, scheduler):
    t, assistant, task = await _setup(client, idp, world, mcp_gw, resolver)
    tid = uuid.UUID(task["id"])
    tenant_id, record = world.agent_tasks[tid]
    world.agent_tasks[tid] = (tenant_id, replace(record, level=3))           # kademe 3, ama ölçüm yok
    keys, runs = _Keys(), _Runs()
    assert await TaskFire(world, scheduler, keys, runs).fire(t.id, tid) == "started"
    assert keys.levels == [2]                                                  # koşu kademe 2'yle
    got = (await client.get(f"/tasks/{tid}")).json()
    assert got["level"] == 2 and got["lowered_reason"].startswith("Ölçüm kapısı tutmuyor")
    assert any(j.workflow == "platform.notify" and ":lowered:" in j.job_id for j in world.jobs)


async def test_fire_skips_while_task_awaits_approval(client, idp, world, mcp_gw, resolver, scheduler):
    """K5: görevin thread'i onayda dururken yeni koşu başlamaz (karar gelince aynı thread sürer)."""
    t, assistant, task = await _setup(client, idp, world, mcp_gw, resolver)
    tid = uuid.UUID(task["id"])
    world.__dict__.setdefault("task_runs", []).append(
        {"tenant": t.id, "task": tid, "status": "interrupted", "id": uuid.uuid4(), "at": datetime.now(UTC),
         "action": {"id": str(uuid.uuid4()), "tool": TOOL}})
    runs = _Runs()
    assert await TaskFire(world, scheduler, _Keys(), runs).fire(t.id, tid) == "skipped" and runs.started == []


async def test_gate_uses_published_connections_not_draft(client, idp, world, mcp_gw, resolver, scheduler):
    """Taslakta bağlantı çıkarılsa da yayındaki sürüm bağlıysa kural sayılır (kanal yayındaki sürümü çalıştırır)."""
    t, assistant, task = await _setup(client, idp, world, mcp_gw, resolver)
    _eval(world, t, assistant)
    draft = {"name": "İzin görevlisi", "definition": {"model": "strong", "system_prompt": "İzin talebi aç.",
                                                       "tools": [], "mcp": [], "mcp_write": False}}
    assert (await client.put(f"/assistants/{assistant['id']}", json=draft, headers=CSRF)).status_code == 200
    assert (await _gate(client, task))["passed"] is True


async def test_member_requests_and_withdraws_own_request(client, idp, world, mcp_gw, resolver, scheduler):
    """Üye kendi görevi için kademe 3 ister ve kendi isteğini geri çeker; başka üyenin isteğini göremez (404)."""
    t, assistant, _ = await _setup(client, idp, world, mcp_gw, resolver)
    _eval(world, t, assistant)
    world.add_user(t, "u-uye", role=Role.MEMBER)
    world.add_user(t, "u-diger", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    task = (await client.post("/tasks", json=_body(assistant["id"], name="Üyenin görevi", level=2),
                              headers=CSRF)).json()
    r = await client.post(f"/tasks/{task['id']}/autonomy", json={}, headers=CSRF)
    assert r.status_code == 202, r.text
    cr = r.json()["change_request"]["id"]
    assert (await _gate(client, task))["pending_request_id"] == cr
    await sign_in(client, idp, claims("u-diger"))
    assert (await client.post(f"/change-requests/{cr}/withdraw", headers=CSRF)).status_code == 404
    await sign_in(client, idp, claims("u-acme"))
    assert (await client.post(f"/change-requests/{cr}/withdraw", headers=CSRF)).status_code == 403   # yönetici
    await sign_in(client, idp, claims("u-uye"))
    r = await client.post(f"/change-requests/{cr}/withdraw", headers=CSRF)
    assert r.status_code == 200 and r.json()["status"] == "withdrawn"
    assert (await _gate(client, task))["pending_request_id"] is None
