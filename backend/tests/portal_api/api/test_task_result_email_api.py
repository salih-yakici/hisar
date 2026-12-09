"""TB3 (K-E, ADR-073 eki): görev sonucu e-postası — kurum açmadan seçilemez; giden metin kurumun koruma kurallarıyla
maskeli; kurum ya da görev sonradan kapatırsa metin gitmez; desen paketi yoksa yalnızca bağlantı."""
import uuid
from types import SimpleNamespace

import pytest

from hisar_core.config import INFRA_DIR
from hisar_core.limits import Limit
from modules.guard.adapters.pack import load_pack
from modules.guard.adapters.storage_masker import StorageUnitMasker
from modules.platform.contract import Notice, notify_job
from tests.contracts.core.fakes import deliver_notices

from .conftest import CSRF
from .test_tasks_api import _body, _task

PACK = load_pack(INFRA_DIR.parent / "catalog" / "guardrails" / "kvkk.yaml")
ANSWER = "Müşteri Ayşe, TC kimlik numaram 10000000146, telefon 0532 123 45 67. Üç açık kart var."


class _NoRules:
    """Kurumun koruma profili ve tabanı yok (sahte dünya guard tablosu taşımaz): yalnızca paket, MASKE kipinde."""

    async def get_default(self):
        return None

    async def get(self):
        return None


class _GuardMasker:
    """Portalın bağladığı `StorageUnitMasker` (KS adım 17), kuralsız kurumun guard tablolarıyla."""

    async def for_tenant(self, uow):
        return await StorageUnitMasker(PACK).for_tenant(SimpleNamespace(guard_profiles=_NoRules(),
                                                                          guard_floor=_NoRules()))


def _allow(world, tenant, on=1):
    world.__dict__.setdefault("limit_overrides", {}).setdefault(tenant.id, {})[Limit.TASK_RESULT_EMAIL] = on


async def _emailing_task(client, world, idp, scheduler):
    t, assistant, task = await _task(client, world, idp, scheduler)
    _allow(world, t)
    r = await client.put(f"/tasks/{task['id']}", json=_body(assistant["id"], email_result=True), headers=CSRF)
    assert r.status_code == 200, r.text
    assert r.json()["email_result"] is True
    run_id = uuid.uuid4()
    world.__dict__.setdefault("task_runs", []).append(
        {"tenant": t.id, "task": uuid.UUID(task["id"]), "status": "success", "id": run_id, "at": None,
         "answer": ANSWER})
    world.jobs.append(notify_job(t.id, Notice.TASK_RESULT, f"{task['id']}:{run_id}:u-acme"))
    return t, task, run_id


async def test_tenant_must_allow_before_task_can_choose(client, idp, world, scheduler):
    t, assistant, task = await _task(client, world, idp, scheduler)
    assert task["email_result"] is False                                  # varsayılan kapalı
    r = await client.put(f"/tasks/{task['id']}", json=_body(assistant["id"], email_result=True), headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "task_result_email_disabled")
    r = await client.post("/tasks", json=_body(assistant["id"], email_result=True, name="İkinci"), headers=CSRF)
    assert r.status_code == 409


async def test_result_goes_masked_and_is_audited(client, idp, world, scheduler, notifier):
    t, task, run_id = await _emailing_task(client, world, idp, scheduler)
    assert await deliver_notices(world, notifier, masker=_GuardMasker()) == [True]
    (to, task_id, text, truncated), = notifier.results
    assert (to, task_id, truncated) == ("u-acme@test", task["id"], False)
    assert "10000000146" not in text and "123 45 67" not in text and "Üç açık kart var." in text
    assert not getattr(notifier, "tasks", [])                              # ayrıca "tamamlandı" e-postası yok
    _, action, resource, detail = world.audit[-1]
    assert (action, resource, detail["run_id"]) == ("task.result_emailed", task["id"], str(run_id))
    assert set(detail) == {"run_id", "chars"}                               # kayıtta metin yok


@pytest.mark.parametrize("masker", [None, "pack"])
async def test_no_text_when_tenant_turned_it_off_or_no_pack(client, idp, world, scheduler, notifier,
                                                            masker):
    t, task, _ = await _emailing_task(client, world, idp, scheduler)
    if masker:
        _allow(world, t, 0)                       # kurum sonradan kapattı → bildirim tercihi "failure": hiç e-posta yok
        assert await deliver_notices(world, notifier, masker=_GuardMasker()) == [False]
        assert not getattr(notifier, "tasks", [])
    else:                                         # desen paketi yok: maskesiz metin gitmez, yalnızca bağlantı
        assert await deliver_notices(world, notifier) == [True]
        assert notifier.tasks == [("u-acme@test", task["id"], "completed")]
    assert not getattr(notifier, "results", [])
