"""KK-B HTTP sözleşmesi: asistan işlemine dört göz — isteyen kartından ikinci onaya gönderir (yalnızca kendi işlemi),
Onay istekleri'nde işlem tam görünür, başka bir yönetici onaylar (kural kişi seçtiyse yalnızca onlar), ret gerekçeyle
döner ve yeniden gönderilebilir; işlem sonuçlandıysa istek geçersiz olur."""
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from hisar_core.identity import Role
from modules.harness.domain.four_eyes import FourEyesAction
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in
from .test_assistants_api import _setup

ARGS = {"projectKey": "SCRUM", "summary": "CVE-2024-21762 acil yama", "priority": {"name": "Highest"}}


def _action(t, world, approvers=(), **kw):
    a = FourEyesAction(uuid4(), "u-ayse", "jira-asistani", "jira", "createJiraIssue", ARGS, "pending",
                       datetime.now(UTC) + timedelta(hours=24), "th-1", True, approvers, None, None, None)
    a = replace(a, **kw)
    world.__dict__.setdefault("actions", {}).setdefault(t.id, {})[a.id] = a
    return a


async def _as(client, idp, subject):
    await sign_in(client, idp, claims(subject))


async def test_request_then_other_admin_approves(client, idp, world):
    t = await _setup(client, idp, world)                                    # u-acme: admin
    world.add_user(t, "u-ikinci", role=Role.ADMIN)
    world.add_user(t, "u-ayse", role=Role.MEMBER)
    action = _action(t, world)
    url = f"/actions/{action.id}/second-approval"
    await _as(client, idp, "u-ayse")
    body = (await client.get(url)).json()
    assert body["state"] == "none" and sorted(body["approvers"]) == ["u-acme@test", "u-ikinci@test"]
    r = await client.post(url, json={"note": "Bugün kapatmamız lazım"}, headers=CSRF)
    assert r.status_code == 200, r.text
    assert r.json()["state"] == "pending" and r.json()["request_id"]
    assert (await client.post(url, json={}, headers=CSRF)).json()["request_id"] == r.json()["request_id"]  # aynısı

    await _as(client, idp, "u-acme")
    assert (await client.get(url)).status_code == 404                       # başkasının işlemi
    (cr,) = [c for c in (await client.get("/change-requests")).json() if c["kind"] == "agent_action"]
    assert cr["action"]["arguments"] == ARGS and cr["action"]["connection"] == "jira" and cr["note"]
    assert any(i["field"] == "summary" for i in cr["summary"])
    r = await client.post(f"/change-requests/{cr['id']}/approve", headers=CSRF)
    assert r.status_code == 200, r.text
    assert world.actions[t.id][action.id].second_by == "u-acme"
    await _as(client, idp, "u-ayse")
    body = (await client.get(url)).json()
    assert (body["state"], body["decided_by"]) == ("approved", "u-acme@test")


async def test_reject_returns_note_and_can_be_resent_named_approvers_and_stale(client, idp, world):
    t = await _setup(client, idp, world)
    second = world.add_user(t, "u-ikinci", role=Role.ADMIN)
    world.add_user(t, "u-ayse", role=Role.MEMBER)
    action = _action(t, world, approvers=(str(second.id),))
    url = f"/actions/{action.id}/second-approval"
    await _as(client, idp, "u-ayse")
    assert (await client.get(url)).json()["approvers"] == ["u-ikinci@test"]       # kural kişi seçti
    cr = (await client.post(url, json={}, headers=CSRF)).json()["request_id"]
    await _as(client, idp, "u-acme")
    r = await client.post(f"/change-requests/{cr}/approve", headers=CSRF)
    assert r.json()["error"]["code"] == "forbidden"                           # seçilmeyen yönetici onaylayamaz
    await _as(client, idp, "u-ikinci")
    r = await client.post(f"/change-requests/{cr}/reject", json={"note": "Önce CAB toplantısı"}, headers=CSRF)
    assert r.status_code == 200, r.text
    await _as(client, idp, "u-ayse")
    body = (await client.get(url)).json()
    assert (body["state"], body["note"], body["decided_by"]) == ("rejected", "Önce CAB toplantısı", "u-ikinci@test")
    again = (await client.post(url, json={}, headers=CSRF)).json()
    assert again["state"] == "pending" and again["request_id"] != cr                # yeniden gönderildi

    world.actions[t.id][action.id] = replace(world.actions[t.id][action.id], status="rejected")   # isteyen vazgeçti
    await _as(client, idp, "u-ikinci")
    r = await client.post(f"/change-requests/{again['request_id']}/approve", headers=CSRF)
    assert r.json()["error"]["code"] == "change_request_stale"


async def test_request_carries_the_outcome_warning_only_when_there_is_one(client, idp, world):
    """İkinci onaylayan da kartın uyarısını görür (CY2 Y3): alan isteğin dondurulmuş yükünde, yalnız uyarı varken."""
    t = await _setup(client, idp, world)
    world.add_user(t, "u-ikinci", role=Role.ADMIN)
    for warned in (True, False):
        action = _action(t, world, user_subject="u-acme")
        world.__dict__.setdefault("unknown_actions", set()).update({action.id} if warned else ())
        r = await client.post(f"/actions/{action.id}/second-approval", json={}, headers=CSRF)
        (request,) = [c for _, c in world.approvals["requests"].values() if str(c.id) == r.json()["request_id"]]
        assert request.payload.get("outcome_unknown_before") is (True if warned else None)


async def test_closed_request_does_not_approve_the_action(client, idp, world, monkeypatch):
    """İstek okunduktan sonra reddedildi (G9): ikinci onay işleme yazılmaz."""
    from modules.harness.services.action_approvals import ActionApprovalsService
    t = await _setup(client, idp, world)
    world.add_user(t, "u-ikinci", role=Role.ADMIN)
    action = _action(t, world, user_subject="u-acme")
    cr = (await client.post(f"/actions/{action.id}/second-approval", json={}, headers=CSRF)).json()["request_id"]
    apply = ActionApprovalsService.apply

    async def late(self, actor, request):
        async with self._scope(actor.tenant_id) as uow:
            await uow.approvals.decide(request.id, "rejected", "u-baska", "olmaz")
        await apply(self, actor, request)
    monkeypatch.setattr(ActionApprovalsService, "apply", late)
    await _as(client, idp, "u-ikinci")
    r = await client.post(f"/change-requests/{cr}/approve", headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "change_request_closed")
    assert world.actions[t.id][action.id].second_by is None


async def test_needs_another_admin(client, idp, world):
    t = await _setup(client, idp, world)
    world.add_user(t, "u-ayse", role=Role.MEMBER)
    action = _action(t, world, user_subject="u-acme")                       # tek yönetici kendisi
    r = await client.post(f"/actions/{action.id}/second-approval", json={}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "four_eyes_needs_two_admins")
    plain = _action(t, world, user_subject="u-acme", four_eyes=False)
    assert (await client.get(f"/actions/{plain.id}/second-approval")).status_code == 404


async def test_task_run_resumes_itself_once_second_admin_approves(client, idp, world, scheduler):
    """Görev kanalında (OT): ikinci onay koşuyu sürdüren işi kuyruğa koyar (istekte servise gidilmez); iş, sahibinin
    yeni görev anahtarıyla onay ucuna gider. Sonradan gelen ret 409: kart ve istek aynı durumda (CY2 K6)."""
    import uuid

    from modules.harness.services.task_fire import TaskFire

    from .test_tasks_api import _Keys, _task

    t, _, task = await _task(client, world, idp, scheduler)                # sahibi u-acme
    world.team_ids[t.id] = "team-acme"
    world.add_user(t, "u-ikinci", role=Role.ADMIN)
    action = _action(t, world, user_subject="u-acme")
    run_id = uuid.uuid4()
    world.__dict__.setdefault("task_runs", []).append(
        {"tenant": t.id, "task": uuid.UUID(task["id"]), "status": "interrupted", "id": run_id,
         "at": datetime.now(UTC), "action": {"id": str(action.id), "tool": "createJiraIssue", "four_eyes": True,
                                                    "outcome_unknown_before": True}})
    (card,) = (await client.get("/tasks/approvals")).json()
    assert card["four_eyes"] is True and card["outcome_unknown_before"] is True          # CY2 Y3: görev kartı
    acted, keys = [], _Keys()

    class Runs:
        async def act(self, key, rid, aid, decision):
            acted.append((key, rid, aid, decision))
    fire = TaskFire(world, scheduler, keys, Runs())
    url = f"/actions/{action.id}/second-approval"
    cr = (await client.post(url, json={}, headers=CSRF)).json()["request_id"]
    assert await fire.resume(t.id, action.id) == "skipped"                  # ikinci onay gelmeden sürmez
    await _as(client, idp, "u-ikinci")
    r = await client.post(f"/change-requests/{cr}/approve", headers=CSRF)
    assert (r.status_code, r.json()["status"]) == (200, "approved")
    (job,) = [j for j in world.jobs if j.workflow == "harness.resume_task"]
    assert (job.job_id, job.args) == (f"task-resume:{action.id}", (str(t.id), str(action.id)))
    r = await client.post(f"/change-requests/{cr}/reject", json={"note": "Geç kaldım"}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "change_request_closed")
    assert world.actions[t.id][action.id].second_by == "u-ikinci"

    assert await fire.resume(*(uuid.UUID(a) for a in job.args)) == "resumed"
    assert acted == [("sk-task", run_id, action.id, {"decision": "approve"})] and keys.minted[0][0] == "u-acme"
    for closed in ({"status": "approved"}, {"status": "rejected"}, {"expires_at": datetime.now(UTC)}):
        world.actions[t.id][action.id] = replace(action, second_by="u-ikinci", **closed)
        assert await fire.resume(t.id, action.id) == "skipped"
    chat = _action(t, world, user_subject="u-acme", second_by="u-ikinci")    # sohbet işlemi: koşusu yok, isteyen basar
    assert await fire.resume(t.id, chat.id) == "skipped" and len(acted) == 1
