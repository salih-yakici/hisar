"""CY2 K6 / G9: onaylanan istek türlerinin hepsi kararı değişiklikle aynı işlemde kendisi yazar; tek istisna
`agent_action` (yinelenebilir; görev sürdürme düşerse yeniden onaylanır, kararı `approve` yazar).

Portalın gerçek bileşimi dolaşılır: `approve`'un kararı tamamlayan adımı kapatılır, uygulayandan sonra istek hâlâ
bekliyorsa kararı o yazmıyor demektir. Yeni tür burada senaryosu olmadan eklenemez."""
from collections.abc import Awaitable, Callable
from types import SimpleNamespace

import pytest

from hisar_core.identity import Role
from modules.platform.contract import ApprovalRules, ChangeKind
from modules.platform.services.change_requests import ChangeRequestsService
from tests.contracts.platform.fakes import claims

from . import test_task_autonomy_api as autonomy
from .conftest import CSRF, sign_in
from .test_action_approvals_api import _action
from .test_assistants_api import _create, _setup
from .test_collection_archive_api import _collection, _ready
from .test_mcp_api import _approve, _connect
from .test_skills_api import _skill


async def _tenant(x):
    x.t = await _setup(x.client, x.idp, x.world)


def _four_eyes(x) -> None:
    x.world.__dict__.setdefault("approvals", {}).setdefault("rules", {})[x.t.id] = ApprovalRules(True, True, True, True)


async def _asked(x, method: str, path: str, body: dict | None = None) -> str:
    """İsteği açan çağrı (dört göz açık): 202 ve istek kimliği."""
    r = await x.client.request(method, path, headers=CSRF, **({"json": body} if body is not None else {}))
    assert r.status_code == 202, r.text
    return r.json()["change_request"]["id"]


async def _publish(x):
    await _tenant(x)
    a = await _create(x.client, [], publish=False)
    _four_eyes(x)
    return await _asked(x, "POST", f"/assistants/{a['id']}/publish", {"note": "İlk"})


async def _promote(x):
    await _tenant(x)
    a = await _create(x.client, [], publish=False)
    r = await x.client.post(f"/assistants/{a['id']}/publish", json={"note": "Teste", "target": "test"}, headers=CSRF)
    assert r.status_code == 200, r.text
    _four_eyes(x)
    return await _asked(x, "POST", f"/assistants/{a['id']}/promote")


async def _publish_skill(x):
    await _tenant(x)
    s = await _skill(x.client)
    _four_eyes(x)
    return await _asked(x, "POST", f"/skills/{s['slug']}/publish", {"note": "İlk"})


async def _publish_rules(x):
    await _tenant(x)
    _four_eyes(x)
    return await _asked(x, "PUT", "/tenants/me/publish-rules", {"four_eyes_rules": False})


async def _connection(x) -> dict:
    await _tenant(x)
    c = await _connect(x.client)
    await _approve(x.client, x.world, x.mcp_gw, x.resolver, x.t, c["id"])
    _four_eyes(x)
    return c


async def _write_tools(x):
    c = await _connection(x)
    return await _asked(x, "PUT", f"/mcp/connections/{c['id']}/tools",
                        {"tools": ["izin_bakiyesi"], "write_tools": ["izin_talebi_olustur"]})


async def _tool_rule(x):
    c = await _connection(x)
    return await _asked(x, "POST", "/mcp/rules", {"name": "Uzun izin", "connection": c["slug"], "tool": "*",
                                                  "effect": "deny", "conditions": []})


async def _task_autonomy(x):
    x.t, assistant, task = await autonomy._setup(x.client, x.idp, x.world, x.mcp_gw, x.resolver)
    autonomy._eval(x.world, x.t, assistant)
    x.world.add_user(x.t, "u-ikinci", role=Role.ADMIN)
    return await _asked(x, "POST", f"/tasks/{task['id']}/autonomy", {})


async def _agent_action(x):
    await _tenant(x)
    x.world.add_user(x.t, "u-ikinci", role=Role.ADMIN)
    x.world.add_user(x.t, "u-ayse", role=Role.MEMBER)
    action = _action(x.t, x.world)
    await sign_in(x.client, x.idp, claims("u-ayse"))
    r = await x.client.post(f"/actions/{action.id}/second-approval", json={}, headers=CSRF)
    assert r.status_code == 200, r.text
    return r.json()["request_id"]


async def _delete(x, path: str):
    assert (await x.client.post(f"{path}/archive", headers=CSRF, json={})).status_code == 204
    _four_eyes(x)
    x.world.add_user(x.t, "u-kurul", role=Role.MEMBER, groups=("kurul",))
    await sign_in(x.client, x.idp, claims("u-kurul"))
    return await _asked(x, "DELETE", path)


async def _delete_assistant(x):
    await _tenant(x)
    a = await _create(x.client, [])
    r = await x.client.put(f"/assistants/{a['id']}/access",
                           json={"allowed_groups": ["kurul"], "delete_groups": ["kurul"]}, headers=CSRF)
    assert r.status_code == 200, r.text
    return await _delete(x, f"/assistants/{a['id']}")


async def _delete_collection(x):
    await _tenant(x)
    col = await _collection(x.client, delete_groups=["kurul"])
    _ready(x.world)
    return await _delete(x, f"/collections/{col['id']}")


CASES: dict[str, tuple[ChangeKind, Callable[..., Awaitable[str]]]] = {
    "yayin": (ChangeKind.ASSISTANT_PUBLISH, _publish),
    "uretime-alma": (ChangeKind.ASSISTANT_PROMOTE, _promote),
    "skill": (ChangeKind.SKILL_PUBLISH, _publish_skill),
    "yayin-kurallari": (ChangeKind.PUBLISH_RULES, _publish_rules),
    "yazma-araci": (ChangeKind.MCP_WRITE_TOOLS, _write_tools),
    "kurum-kurali": (ChangeKind.TOOL_RULES, _tool_rule),
    "gorev-kademesi": (ChangeKind.TASK_AUTONOMY, _task_autonomy),
    "asistan-islemi": (ChangeKind.AGENT_ACTION, _agent_action),
    "asistan-silme": (ChangeKind.RESOURCE_DELETE, _delete_assistant),
    "koleksiyon-silme": (ChangeKind.RESOURCE_DELETE, _delete_collection),
}


@pytest.mark.parametrize("name", CASES)
async def test_only_the_agent_action_applier_leaves_the_decision_to_approve(client, idp, world, mcp_gw, resolver,
                                                                           scheduler, monkeypatch, name):
    kind, ask = CASES[name]
    x = SimpleNamespace(client=client, idp=idp, world=world, mcp_gw=mcp_gw, resolver=resolver, t=None)
    request_id = await ask(x)
    if "u-ikinci" not in world.users[x.t.id]:
        world.add_user(x.t, "u-ikinci", role=Role.ADMIN)
    registered = set()

    async def only_apply(self, actor, request_id):
        registered.update(self._appliers)
        request = await self.get(actor, request_id)
        await self._appliers[request.kind](actor, request)
        return await self.get(actor, request_id)
    monkeypatch.setattr(ChangeRequestsService, "approve", only_apply)
    await sign_in(client, idp, claims("u-ikinci"))
    r = await client.post(f"/change-requests/{request_id}/approve", headers=CSRF)
    assert r.status_code == 200, r.text
    assert (r.json()["kind"], r.json()["status"]) == (kind, "pending" if kind == ChangeKind.AGENT_ACTION else "approved")
    assert registered == {k for k, _ in CASES.values()} == set(ChangeKind)       # kayıtlı her türün senaryosu var
