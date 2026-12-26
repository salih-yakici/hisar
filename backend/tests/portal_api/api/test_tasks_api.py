"""HTTP sözleşmesi + tetikleme: otonom görevler (OT O1, ADR-073). Yönetim owner/admin (K2); zamanlama DBOS'ta ve
satırla tutarlı; tetikte sahibi / asistan / erişim / üst üste hata / günlük sınır denetlenir; koşu sahibinin
kimliği ve gruplarıyla, görev kimlikli anahtarla başlar."""
import uuid
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest
from prometheus_client import REGISTRY

from apps.portal_api import dependencies as deps
from hisar_core.config import get_settings
from hisar_core.errors import AppError
from hisar_core.identity import Role
from hisar_core.permissions import permissions_for_role
from modules.harness.services.tasks import TaskFire
from modules.platform.contract import Notice
from tests.contracts.platform.fakes import claims

from .conftest import CSRF, sign_in
from .test_assistants_api import _create, _setup


def _body(assistant_id, **kw):
    return {"name": "Sabah özeti", "assistant_id": assistant_id, "instructions": "Açık kartları özetle.",
            "cron": "30 8 * * 1-5", **kw}


async def _task(client, world, idp, scheduler):
    t = await _setup(client, idp, world)
    assistant = await _create(client, [])
    r = await client.post("/tasks", json=_body(assistant["id"]), headers=CSRF)
    assert r.status_code == 201, r.text
    return t, assistant, r.json()


async def test_create_schedules_and_audits(client, idp, world, scheduler):
    t, _, task = await _task(client, world, idp, scheduler)
    tid = uuid.UUID(task["id"])
    assert task["enabled"] and task["owner_subject"] == "u-acme" and task["notify"] == "failure" and task["mine"]
    assert scheduler.schedules[tid] == {"tenant": t.id, "cron": "30 8 * * 1-5", "status": "ACTIVE",
                                        "timezone": get_settings().default_timezone}     # kurumun dilimi (DZ3 A5)
    assert any(a == "task.created" for tid_, a, _, _ in world.audit if tid_ == t.id)


@pytest.mark.parametrize("cron", ["*/10 * * * *", "* * * * *", "0 0 8 * * *", "0-30 8 * * *", "5,35 8 * * *"])
async def test_more_often_than_hourly_or_bad_cron_rejected(client, idp, world, scheduler, cron):
    await _setup(client, idp, world)
    assistant = await _create(client, [])
    r = await client.post("/tasks", json=_body(assistant["id"], cron=cron), headers=CSRF)
    assert r.status_code == 422 and r.json()["error"]["code"] == "task_schedule_invalid"
    assert scheduler.schedules == {}


async def test_schedule_failure_rolls_back_row(client, idp, world, scheduler):
    await _setup(client, idp, world)
    assistant = await _create(client, [])
    scheduler.broken = True
    r = await client.post("/tasks", json=_body(assistant["id"]), headers=CSRF)
    assert r.status_code == 422
    assert (await client.get("/tasks")).json() == []


async def test_unpublished_assistant_limit_and_member_forbidden(client, idp, world, scheduler):
    t = await _setup(client, idp, world)
    draft = await _create(client, [], name="Taslak", publish=False)
    r = await client.post("/tasks", json=_body(draft["id"]), headers=CSRF)
    assert r.status_code == 409 and r.json()["error"]["code"] == "task_assistant_unpublished"
    world.tasks_per_tenant = 0
    published = await _create(client, [], name="Yayında")
    r = await client.post("/tasks", json=_body(published["id"]), headers=CSRF)
    assert r.json()["error"]["code"] == "tasks_disabled"
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    assert (await client.get("/tasks")).json() == []                           # O2: üye yalnızca kendi görevleri


async def test_pause_resume_update_run_now_stop_all_delete(client, idp, world, scheduler):
    _, assistant, task = await _task(client, world, idp, scheduler)
    tid = uuid.UUID(task["id"])
    r = await client.post(f"/tasks/{tid}/pause", headers=CSRF)
    assert r.json()["enabled"] is False and r.json()["paused_reason"] == "Durduruldu"
    assert scheduler.schedules[tid]["status"] == "PAUSED"
    r = await client.post(f"/tasks/{tid}/run", headers=CSRF)
    assert r.status_code == 409 and r.json()["error"]["code"] == "task_paused"
    r = await client.post(f"/tasks/{tid}/resume", headers=CSRF)
    assert r.json()["enabled"] is True and r.json()["paused_reason"] is None
    assert (await client.post(f"/tasks/{tid}/run", headers=CSRF)).status_code == 202
    assert scheduler.triggered == [tid]
    r = await client.put(f"/tasks/{tid}", json=_body(assistant["id"], cron="0 */2 * * *", notify="always"),
                         headers=CSRF)
    assert r.json()["cron"] == "0 */2 * * *" and scheduler.schedules[tid]["cron"] == "0 */2 * * *"
    r = await client.post("/tasks/stop-all", headers=CSRF)
    assert r.json() == {"count": 1} and scheduler.schedules[tid]["status"] == "PAUSED"
    assert (await client.delete(f"/tasks/{tid}", headers=CSRF)).status_code == 204
    assert tid not in scheduler.schedules and (await client.get(f"/tasks/{tid}")).status_code == 404


class _Keys:
    def __init__(self):
        self.minted, self.levels = [], []

    async def __call__(self, tenant_id, team, slug, subject, groups, manager, task_id, level=0, tpm=0,
                       max_spend_cents=0):
        self.minted.append((subject, groups, manager, task_id))
        self.budget = (tpm, max_spend_cents)
        self.levels.append(level)
        return "sk-task"


class _Runs:
    def __init__(self, fail=False):
        self.started, self.fail, self.triggers = [], fail, {}

    async def start(self, key, slug, instructions, idempotency_key=None):
        if self.fail:
            raise AppError("assistant_unavailable", 502, "x")
        if idempotency_key in self.triggers:                      # agent-service: aynı anahtar ilk koşuyu döner
            body, run_id = self.triggers[idempotency_key]
            if body != (slug, instructions):
                raise AppError("idempotency_key_reused", 422, "x")
            return run_id
        self.started.append((key, slug, instructions))
        run_id = uuid.uuid4()
        if idempotency_key:
            self.triggers[idempotency_key] = (slug, instructions), run_id
        return run_id


async def test_fire_starts_run_as_owner_with_task_key(client, idp, world, scheduler):
    t, assistant, task = await _task(client, world, idp, scheduler)
    world.team_ids[t.id] = "team-acme"
    keys, runs = _Keys(), _Runs()
    tid = uuid.UUID(task["id"])
    assert await TaskFire(world, scheduler, keys, runs).fire(t.id, tid) == "started"
    (subject, groups, manager, task_id), = keys.minted
    assert (subject, manager, task_id) == ("u-acme", True, tid)
    assert keys.budget == (20000, 0)                          # OT O4: kurumun görev bütçesi anahtara gider
    assert runs.started == [("sk-task", assistant["slug"], "Açık kartları özetle.")]
    assert (await client.get(f"/tasks/{tid}")).json()["last_run_id"] is not None


async def test_recovered_trigger_keeps_one_run_even_if_the_task_was_edited(client, idp, world, scheduler, caplog):
    """CY2 K1 (D9): aynı tetik ilk koşuyu kaydeder; arada talimat değiştiyse ikinci koşu açılmaz, içeriksiz loglanır."""
    t, assistant, task = await _task(client, world, idp, scheduler)
    world.team_ids[t.id] = "team-acme"
    runs, tid = _Runs(), uuid.UUID(task["id"])
    fire = TaskFire(world, scheduler, _Keys(), runs)
    assert [await fire.fire(t.id, tid, trigger="sched-1") for _ in range(2)] == ["started", "started"]
    (_, first), = runs.triggers.values()
    assert (await client.get(f"/tasks/{tid}")).json()["last_run_id"] == str(first)
    await client.put(f"/tasks/{tid}", json=_body(assistant["id"], instructions="Gizli yeni talimat"), headers=CSRF)
    assert await fire.fire(t.id, tid, trigger="sched-1") == "started" and len(runs.started) == 1
    assert "task.changed_after_start" in caplog.text and "Gizli" not in caplog.text
    assert await fire.fire(t.id, tid, trigger="sched-2") == "started" and len(runs.started) == 2      # sonraki tetik


@pytest.mark.parametrize("stop", ["daily_limit", "awaiting"])
async def test_recovered_trigger_records_its_run_even_when_it_is_now_skipped(client, idp, world, scheduler, stop):
    """CY2 K1: süreç koşuyu açıp kaydetmeden düştü; koşu günlük sınırı doldurduysa ya da onayda bekliyorsa kurtarılan
    tetik ikinci koşu açmaz ama ilkini görevin son koşusu olarak kaydeder."""
    t, _, task = await _task(client, world, idp, scheduler)
    world.team_ids[t.id] = "team-acme"
    tid, runs = uuid.UUID(task["id"]), _Runs()
    first = {"tenant": t.id, "task": tid, "id": uuid.uuid4(), "at": datetime.now(UTC),
             **({"status": "interrupted", "action": {"id": "a1"}} if stop == "awaiting" else {"status": "running"})}
    others = [{**first, "task": uuid.uuid4(), "id": uuid.uuid4()} for _ in range(199)] if stop == "daily_limit" else []
    world.__dict__.setdefault("task_runs", []).extend([*others, first])         # kurumun günlük sınırı 200
    assert await TaskFire(world, scheduler, _Keys(), runs).fire(t.id, tid, trigger="sched-1") == "skipped"
    assert runs.started == [] and world.agent_tasks[tid][1].last_run_id == first["id"]


@pytest.mark.parametrize(("left", "result"), [(-1, "started"), (60, "skipped")])
async def test_only_a_card_that_can_still_be_decided_holds_the_next_trigger(client, idp, world, scheduler, left, result):
    """CY2: cevapsız kartın süresi dolunca görev sonraki tetikte çalışır; eski koşu ve onay kutusu olduğu gibi kalır."""
    t, _, task = await _task(client, world, idp, scheduler)
    world.team_ids[t.id] = "team-acme"
    tid, runs, now = uuid.UUID(task["id"]), _Runs(), datetime.now(UTC)
    action = {"id": str(uuid.uuid4()), "connection": "Jira", "tool": "kart_ac", "arguments": {},
              "expires_at": (now + timedelta(seconds=left)).isoformat()}
    old = {"tenant": t.id, "task": tid, "id": uuid.uuid4(), "at": now, "status": "interrupted", "action": action}
    world.__dict__.setdefault("task_runs", []).append(dict(old))
    assert await TaskFire(world, scheduler, _Keys(), runs).fire(t.id, tid, trigger="sched-2") == result
    assert len(runs.started) == (result == "started") and world.task_runs[0] == old
    assert [x["run_id"] for x in (await client.get("/tasks/approvals")).json()] == [str(old["id"])]


async def test_fire_pauses_and_notifies_when_owner_gone_or_failing(client, idp, world, scheduler):
    t, _, task = await _task(client, world, idp, scheduler)
    tid = uuid.UUID(task["id"])
    world.__dict__.setdefault("task_runs", []).extend(
        {"tenant": t.id, "task": tid, "status": "error", "id": uuid.uuid4(), "at": None} for _ in range(3))
    fire = TaskFire(world, scheduler, _Keys(), _Runs())
    paused = REGISTRY.get_sample_value("hisar_task_auto_paused_total", {"reason": "failures"}) or 0
    assert await fire.fire(t.id, tid) == "paused"
    assert REGISTRY.get_sample_value("hisar_task_auto_paused_total", {"reason": "failures"}) == paused + 1
    got = (await client.get(f"/tasks/{tid}")).json()
    assert got["enabled"] is False and "3 koşu" in got["paused_reason"]
    assert scheduler.schedules[tid]["status"] == "PAUSED"
    assert any(j.workflow == "platform.notify" and Notice.TASK_PAUSED in j.job_id for j in world.jobs)
    assert await fire.fire(t.id, tid) == "skipped"                         # durmuş görev koşmaz
    world.task_runs.clear()
    await client.post(f"/tasks/{tid}/resume", headers=CSRF)
    del world.users[t.id]["u-acme"]                                          # sahibi kurumdan çıktı
    assert await fire.fire(t.id, tid) == "paused"



async def test_resume_resets_the_failure_streak(client, idp, world, scheduler):
    """Durmuş görevi "Başlat": eski hatalar yeniden durdurmaz, ilk tetik koşar (yoksa görev bir daha koşamazdı);
    açılıştan sonra yine üst üste hata gelirse durur. Portal sayaç ve eşiği görür."""
    t, _, task = await _task(client, world, idp, scheduler)
    tid = uuid.UUID(task["id"])

    def errors(n):
        return [{"tenant": t.id, "task": tid, "status": "error", "id": uuid.uuid4(), "at": None} for _ in range(n)]

    world.__dict__.setdefault("task_runs", []).extend(errors(3))
    fire = TaskFire(world, scheduler, _Keys(), _Runs())
    assert await fire.fire(t.id, tid) == "paused"
    await client.post(f"/tasks/{tid}/resume", headers=CSRF)
    assert await fire.fire(t.id, tid) == "started"                          # eski üç hata sayılmaz
    world.task_runs.extend(errors(3))
    assert await fire.fire(t.id, tid) == "paused"
    got = (await client.get(f"/tasks/{tid}")).json()
    assert got["failures_to_pause"] == 3 and got["auto_paused"] is True             # zilde "Görev durdu"
    await client.post(f"/tasks/{tid}/resume", headers=CSRF)
    await client.post(f"/tasks/{tid}/pause", headers=CSRF)
    assert (await client.get(f"/tasks/{tid}")).json()["auto_paused"] is False       # elle durdurulan bildirim değil


async def test_failure_threshold_is_the_tenants_limit(client, idp, world, scheduler):
    """Hata sınırı kurumun kısıtı (varsayılan 3, platform aralığı 1–5): 2'ye indirilmiş kurumda iki hatada durur."""
    t, _, task = await _task(client, world, idp, scheduler)
    tid = uuid.UUID(task["id"])
    world.task_failures_to_pause = 2
    world.__dict__.setdefault("task_runs", []).extend(
        {"tenant": t.id, "task": tid, "status": "error", "id": uuid.uuid4(), "at": None} for _ in range(2))
    assert await TaskFire(world, scheduler, _Keys(), _Runs()).fire(t.id, tid) == "paused"
    assert "2 koşu" in (await client.get(f"/tasks/{tid}")).json()["paused_reason"]


async def test_fire_respects_owner_access_and_missing_task(client, idp, world, scheduler):
    t, assistant, task = await _task(client, world, idp, scheduler)
    tid = uuid.UUID(task["id"])
    from dataclasses import replace
    aid = uuid.UUID(assistant["id"])
    tenant_id, stored = world.assistants[aid]
    world.assistants[aid] = (tenant_id, replace(stored, allowed_groups=("finans",)))
    world.users[t.id]["u-acme"] = replace(world.users[t.id]["u-acme"], role=Role.MEMBER,     # izdüşüm de (YT1)
                                          permissions=permissions_for_role("member"))
    fire = TaskFire(world, scheduler, _Keys(), _Runs())
    assert await fire.fire(t.id, tid) == "paused"                            # sahibi bu asistanı kullanamıyor
    ghost = uuid.uuid4()
    scheduler.schedules[ghost] = {"tenant": t.id, "cron": "0 8 * * *", "status": "ACTIVE"}
    assert await fire.fire(t.id, ghost) == "missing" and ghost not in scheduler.schedules


async def test_task_notices_reach_owner_without_content(client, idp, world, scheduler, notifier):
    """Koşu bitti bildirimi (runs-worker kuyruğa koyar, sahibinin kimliğiyle) sahibine gider; içerik yok."""
    from modules.platform.contract import notify_job
    from tests.contracts.core.fakes import deliver_notices
    t, _, task = await _task(client, world, idp, scheduler)
    tid = uuid.UUID(task["id"])
    world.jobs.append(notify_job(t.id, Notice.TASK_RUN, f"{tid}:{uuid.uuid4()}:failed:u-acme"))
    sent = await deliver_notices(world, notifier)
    assert sent and all(sent)
    assert notifier.tasks == [("u-acme@test", str(tid), "failed")]



async def test_member_owns_tasks_admin_sees_all_only_owner_edits(client, idp, world, scheduler):
    """O2 K2: üye kendi adına görev açar (kullanabildiği asistanla, kişi sınırıyla), başkasınınkini görmez; yönetici
    hepsini görür ve durdurur ama düzenleyemez."""
    t, assistant, admin_task = await _task(client, world, idp, scheduler)
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye"))
    assert (await client.get(f"/tasks/{admin_task['id']}")).status_code == 404
    r = await client.post("/tasks", json=_body(assistant["id"], name="Benim özetim", level=2), headers=CSRF)
    assert r.status_code == 201 and r.json()["owner_subject"] == "u-uye" and r.json()["level"] == 2
    mine = r.json()
    assert [x["id"] for x in (await client.get("/tasks")).json()] == [mine["id"]]
    world.tasks_per_user = 1
    r = await client.post("/tasks", json=_body(assistant["id"], name="İkinci"), headers=CSRF)
    assert r.json()["error"]["code"] == "task_limit_reached"
    await sign_in(client, idp, claims("u-acme"))
    assert {x["id"]: x["mine"] for x in (await client.get("/tasks")).json()} == {admin_task["id"]: True,
                                                                                 mine["id"]: False}
    r = await client.put(f"/tasks/{mine['id']}", json=_body(assistant["id"]), headers=CSRF)
    assert r.status_code == 403
    assert (await client.post(f"/tasks/{mine['id']}/pause", headers=CSRF)).json()["enabled"] is False


async def test_apply_enqueues_one_off_level_two_run(client, idp, world, scheduler):
    t, _, task = await _task(client, world, idp, scheduler)
    world.jobs.clear()
    assert (await client.post(f"/tasks/{task['id']}/apply", headers=CSRF)).status_code == 202
    (job,) = [j for j in world.jobs if j.workflow == "harness.run_task_once"]
    assert tuple(map(str, job.args)) == (str(t.id), task["id"], "2", "")
    assert scheduler.triggered == []                                          # zamanlama tetiklenmez


async def test_approval_inbox_is_owners_and_decision_uses_fresh_task_key(client, idp, world, scheduler, gateway):
    """O2: kademe 2'de duran koşunun işlemi sahibinin onay kutusunda; karar portaldan, sahibine yeni (kademe 2)
    görev anahtarıyla /v1/runs onay ucuna."""
    t, _, task = await _task(client, world, idp, scheduler)
    world.team_ids[t.id] = "team-acme"
    tid, run_id, action_id = uuid.UUID(task["id"]), uuid.uuid4(), uuid.uuid4()
    action = {"id": str(action_id), "connection": "Jira", "tool": "kart_ac", "arguments": {"baslik": "x"},
              "expires_at": "2026-10-20T10:00:00+00:00"}
    world.__dict__.setdefault("task_runs", []).append(
        {"tenant": t.id, "task": tid, "status": "interrupted", "id": run_id, "at": None, "action": action})
    from datetime import UTC, datetime
    world.task_runs[-1]["at"] = datetime.now(UTC)
    acted = []

    class Runs:
        async def act(self, key, rid, aid, decision):
            acted.append((key, rid, aid, decision))

    client._transport.app.dependency_overrides[deps.get_task_runs] = lambda: Runs()  # type: ignore[attr-defined]
    inbox = (await client.get("/tasks/approvals")).json()
    assert [(x["task_name"], x["tool"], x["arguments"]) for x in inbox] == [("Sabah özeti", "kart_ac", {"baslik": "x"})]
    r = await client.post(f"/tasks/approvals/{run_id}/{action_id}",
                          json={"decision": "edit", "args": {"baslik": "Düzeltilmiş"}}, headers=CSRF)
    assert r.status_code == 202
    (key, rid, aid, decision), = acted
    assert (rid, aid) == (run_id, action_id) and key.startswith("sk-task-")
    assert decision == {"decision": "edit", "args": {"baslik": "Düzeltilmiş"}}       # OT O4: düzenle taşınır
    assert gateway.task_keys[key][3] == tid                                   # sahibin görev anahtarı
    r = await client.post(f"/tasks/approvals/{run_id}/{uuid.uuid4()}", json={"decision": "approve"}, headers=CSRF)
    assert r.status_code == 404
    t2 = world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims(t2.subject))
    assert (await client.get("/tasks/approvals")).json() == []                # başkasının onayı görünmez


SOURCE = {"n": 1, "document_id": str(uuid.UUID(int=1)), "filename": "rapor.pdf", "heading_path": [], "page_from": None}


async def test_transcript_only_for_owner_with_steps_and_answer(client, idp, world, scheduler):
    """GK: koşu dökümü görevin sahibine; bilinmeyen koşu ve başkasının görevi 404."""
    from modules.harness.domain.tasks import TaskRunRecord
    _, _, task = await _task(client, world, idp, scheduler)
    tid, rid = uuid.UUID(task["id"]), uuid.uuid4()
    world.task_run_records = {(tid, rid): TaskRunRecord("completed", None, {
        "text": "Bitti.", "steps": [{"tool": "write_todos", "ok": True, "arguments": {"todos": []}}],
        "files": [], "sources": [SOURCE]}, None)}
    r = await client.get(f"/tasks/{tid}/runs/{rid}/transcript")
    assert r.status_code == 200 and r.json()["answer"] == "Bitti." and r.json()["steps"][0]["tool"] == "write_todos"
    assert r.json()["sources"] == [SOURCE]                                       # atıflar sohbetteki gibi
    assert (await client.get(f"/tasks/{tid}/runs/{uuid.uuid4()}/transcript")).status_code == 404
    tenant, row = world.agent_tasks[tid]
    world.agent_tasks[tid] = (tenant, replace(row, owner_subject="baskasi"))       # yönetici de olsa başkasının
    assert (await client.get(f"/tasks/{tid}/runs/{rid}/transcript")).status_code == 404


async def test_transcript_steps_typed_running_nested_and_auto(client, idp, world, scheduler):
    """DZ5 adım 5: süren koşuda iç içe ve `running` adımlı, biten koşuda `auto` adımlı döküm şemaya uyar."""
    from modules.harness.domain.tasks import TaskRunRecord
    _, _, task = await _task(client, world, idp, scheduler)
    tid, rid = uuid.UUID(task["id"]), uuid.uuid4()
    nested = {"tool": "sub_task:rapor", "ok": True, "arguments": {}, "running": True,
              "steps": [{"tool": "run_code", "ok": True, "arguments": {"code": "1"}, "duration_ms": 9}]}
    auto = {"tool": "mcp:crm/update", "ok": True, "arguments": {"id": 1}, "auto": True}
    world.task_run_records = {(tid, rid): TaskRunRecord("completed", None, {
        "text": "Bitti.", "steps": [nested, auto],
        "files": [{"id": str(uuid.UUID(int=2)), "name": "r.xlsx", "size": 3, "content_type": "x"}],
        "sources": []}, None)}
    body = (await client.get(f"/tasks/{tid}/runs/{rid}/transcript")).json()
    assert body["steps"][0]["running"] is True and body["steps"][0]["steps"][0]["duration_ms"] == 9
    assert body["steps"][0]["steps"][0]["running"] is False and body["steps"][1]["auto"] is True
    assert body["files"][0]["name"] == "r.xlsx"


def test_task_step_carries_every_step_out_key():
    """`step_out()`'un üretebildiği her anahtar TaskStepOut'ta: Pydantic eksik alanı sessizce düşürürdü."""
    from apps.portal_api.api.harness.schemas import TaskStepOut
    from modules.harness.domain.agent import Step
    from modules.harness.services.run_result import step_out
    child = Step(tool="c", arguments={}, ok=True)
    full = Step(tool="t", arguments={"a": 1}, ok=False, error="timeout", pending=True, dry_run=True, auto=True,
                count=2, empty=True, message="m", link="l", duration_ms=5, catalog="k", title="T", children=(child,))
    keys = set(step_out(full))
    assert keys <= set(TaskStepOut.model_fields), keys - set(TaskStepOut.model_fields)
    assert TaskStepOut.model_validate(step_out(full)).model_dump(exclude_unset=True) == step_out(full)
