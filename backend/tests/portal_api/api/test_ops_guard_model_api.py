"""Operatör konsolu › Koruma modeli (KS adım 10; ANAYASA §7.5 istisnası): yalnızca platform-operator; açık müşteri
sohbet modeli seçilir ya da `null` ile kapatılır; seçim operatörün kimliğiyle geçmişe eklenir (yalnızca ekleme);
açık olmayan model 422 `guard_model_not_available`; CSRF; içerik loglanmaz."""
import logging
from contextlib import asynccontextmanager
from datetime import UTC, datetime

from apps.ops_api.wiring.guard import get_guard_model, get_guard_status
from hisar_core.config import INFRA_DIR
from modules.guard.contract import UNREACHABLE, JudgeError, ServiceStatus
from modules.guard.ports import ModelChange
from modules.guard.services.model import GuardModelService
from modules.inference.adapters.toml_catalog import catalog
from tests.portal_api.api.test_ops_api import CSRF, _login, _operator, client, parts  # noqa: F401 (fikstürler)

CAT = catalog(INFRA_DIR / "models.toml", "ollama")


class Status:
    def __init__(self) -> None:
        self.value = ServiceStatus(True, None, False, None)

    async def status(self):
        return self.value


STATUS = Status()


class FakeModelChanges:
    """`guard_model_changes` sahtesi: yalnızca eklenir (hisar_ops)."""

    def __init__(self) -> None:
        self.rows: list[ModelChange] = []

    async def latest(self):
        return self.rows[-1] if self.rows else None

    async def recent(self, limit):
        return list(reversed(self.rows))[:limit]

    async def record(self, judge_model, changed_by):
        self.rows.append(ModelChange(judge_model, datetime.now(UTC), changed_by))
        return self.rows[-1]


def _install(client) -> FakeModelChanges:  # noqa: F811
    changes = FakeModelChanges()

    @asynccontextmanager
    async def scope():
        yield changes
    app = client._transport.app
    app.dependency_overrides[get_guard_model] = lambda: GuardModelService(scope, CAT)
    app.dependency_overrides[get_guard_status] = lambda: STATUS
    return changes


async def test_operator_selects_disables_and_history(client, parts, caplog):  # noqa: F811
    _, _, idp, _ = parts
    changes = _install(client)
    assert (await client.get("/ops/guard/model")).status_code == 401
    await _login(client, idp, _operator())
    body = (await client.get("/ops/guard/model")).json()
    choice = CAT.judge_choices()[0]
    assert body["model"] is None and body["name"] is None and body["changes"] == []
    assert {c["key"] for c in body["choices"]} == {m.key for m in CAT.judge_choices()}

    assert (await client.put("/ops/guard/model", json={"model": choice.key})).status_code == 403     # CSRF
    caplog.set_level(logging.INFO)
    r = await client.put("/ops/guard/model", json={"model": choice.key}, headers=CSRF)
    assert r.status_code == 200, r.text
    assert (r.json()["model"], r.json()["name"]) == (choice.key, choice.name)
    assert r.json()["changes"][0]["changed_by"] == "ops:nobetci@hisar.test"
    assert any(rec.message == "guard.model_changed" for rec in caplog.records)
    assert "nobetci" not in caplog.text

    r = await client.put("/ops/guard/model", json={"model": None}, headers=CSRF)
    assert r.json()["model"] is None and [c["model"] for c in r.json()["changes"]] == [None, choice.key]
    assert [c.judge_model for c in changes.rows] == [choice.key, None]


async def test_not_open_model_422_and_nothing_written(client, parts):  # noqa: F811
    _, _, idp, _ = parts
    changes = _install(client)
    await _login(client, idp, _operator())
    internal = next(k for k, m in CAT.models.items() if not m.customer or m.kind.value != "chat")
    for bad in ("yok", internal, CAT.judge_choices()[0].name):        # bilinmeyen, iç / sohbet dışı, dış ad
        r = await client.put("/ops/guard/model", json={"model": bad}, headers=CSRF)
        assert (r.status_code, r.json()["error"]["code"]) == (422, "guard_model_not_available"), bad
    r = await client.put("/ops/guard/model", json={"model": ""}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (422, "validation_error")
    assert changes.rows == []


async def test_catalog_editor_cannot_change_guard_model(client, parts):  # noqa: F811
    _, _, idp, _ = parts
    _install(client)
    await _login(client, idp, _operator(roles=("catalog-editor",)))
    for r in (await client.get("/ops/guard/model"),
              await client.put("/ops/guard/model", json={"model": None}, headers=CSRF)):
        assert (r.status_code, r.json()["error"]["code"]) == (403, "operator_role_required")


async def test_health_fields_show_service_and_judge_state(client, parts):  # noqa: F811
    _, _, idp, _ = parts
    _install(client)
    await _login(client, idp, _operator())
    at = datetime(2026, 12, 9, 10, 0, tzinfo=UTC)
    STATUS.value = ServiceStatus(True, "hisar-qwen", False, JudgeError(at, "timeout"))
    health = (await client.get("/ops/guard/model")).json()["health"]
    assert health == {"reachable": True, "judge_healthy": False, "judge_error_at": "2026-12-09T10:00:00Z",
                      "judge_error_reason": "timeout"}
    STATUS.value = UNREACHABLE
    assert (await client.get("/ops/guard/model")).json()["health"]["reachable"] is False
    STATUS.value = ServiceStatus(True, None, False, None)
