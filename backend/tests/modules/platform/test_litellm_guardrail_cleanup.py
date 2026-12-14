"""Eski kurum koruyucularının temizliği (KS adım 21, `make guardrails-sync`): yalnızca `hisar-<kurum>` ve
`-sagla` adları; bağ → politika → koruyucu; yeniden uygulanabilir; ortak koruyucular ve başka adlar kalır. Sahte
yönetici istemcisi (LiteLLM yönetim API'sinin biçimi, httpx MockTransport)."""
import uuid

import httpx
import pytest

from apps.ops_api.config import OpsSettings
from apps.ops_api.wiring import tenants
from hisar_core.errors import AppError
from modules.platform.adapters.litellm_guardrail_cleanup import LiteLLMGuardrailCleanup

A, B = uuid.uuid4(), uuid.uuid4()
LEGACY = [f"hisar-{A}", f"hisar-{A}-sagla", f"hisar-{B}"]
KEEP = ["hisar-koruma", "hisar-koruma-anlam", f"hisar-{A}-baska", "musteri-politikasi", f"x-hisar-{A}"]


class FakeAdmin:
    """LiteLLM yönetim API'sinin temizliğin kullandığı yolları: listeler ve silmeler; çağrı sırası kaydedilir."""

    def __init__(self) -> None:
        names = LEGACY + KEEP
        self.guardrails = {f"g-{i}": n for i, n in enumerate(names)}
        self.policies = set(names)
        self.attachments = {f"a-{i}": n for i, n in enumerate(names)}
        self.calls: list[tuple[str, str, str | None]] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        self.calls.append((request.method, path, request.headers.get("authorization")))
        if request.method == "GET":
            return httpx.Response(200, json={
                "/v2/guardrails/list": {"guardrails": [{"guardrail_id": k, "guardrail_name": v}
                                                       for k, v in self.guardrails.items()]},
                "/policies/list": {"policies": [{"policy_name": n, "version_number": 1} for n in self.policies]},
                "/policies/attachments/list": {"attachments": [{"attachment_id": k, "policy_name": v,
                                                                "teams": ["acme"]}
                                                               for k, v in self.attachments.items()]},
            }[path])
        if path.startswith("/policies/attachments/"):
            del self.attachments[path.rsplit("/", 1)[1]]
        elif path.startswith("/policies/name/"):
            self.policies.discard(path.split("/")[3])
        elif path.startswith("/guardrails/"):
            del self.guardrails[path.rsplit("/", 1)[1]]
        return httpx.Response(200, json={})


async def _run(admin, transport=None):
    async with httpx.AsyncClient(transport=transport or httpx.MockTransport(admin)) as c:
        return await LiteLLMGuardrailCleanup(c, base_url="http://litellm", master_key="sk-master").run()


async def test_removes_only_legacy_tenant_guardrails_policies_and_attachments():
    admin = FakeAdmin()
    done = await _run(admin)
    assert (done.attachments, done.policies, done.guardrails) == (3, 3, 3)
    assert sorted(admin.guardrails.values()) == sorted(KEEP)
    assert admin.policies == set(KEEP) and sorted(admin.attachments.values()) == sorted(KEEP)
    deletes = [p for m, p, _ in admin.calls if m == "DELETE"]
    kinds = [p.split("/")[1] + ("/attachments" if "/attachments/" in p else "") for p in deletes]
    assert kinds == ["policies/attachments"] * 3 + ["policies"] * 3 + ["guardrails"] * 3   # bağ → politika → koruyucu
    assert {auth for _, _, auth in admin.calls} == {"Bearer sk-master"}                  # ana anahtarla (ops CLI)


async def test_is_reapplicable():
    admin = FakeAdmin()
    await _run(admin)
    admin.calls.clear()
    done = await _run(admin)
    assert (done.attachments, done.policies, done.guardrails) == (0, 0, 0)
    assert all(m == "GET" for m, _, _ in admin.calls)


async def test_gateway_failure_is_reported_not_swallowed():
    def down(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("yok")
    with pytest.raises(AppError) as unreachable:
        await _run(None, httpx.MockTransport(down))
    with pytest.raises(AppError) as rejected:
        await _run(None, httpx.MockTransport(lambda r: httpx.Response(500)))
    assert unreachable.value.code == rejected.value.code == "gateway_unavailable"


class FakeScheduleClient:
    def __init__(self) -> None:
        self.deleted: list[str] = []
        self.destroyed = False

    async def delete_schedule_async(self, name: str) -> None:
        self.deleted.append(name)

    def destroy(self) -> None:
        self.destroyed = True


async def test_command_also_deletes_the_retired_reconciler_schedule(monkeypatch):
    """`apply_schedules` kalkan zamanlamayı silmez: komut eski uzlaştırıcının DBOS zamanlamasını da siler."""
    admin, client = FakeAdmin(), FakeScheduleClient()
    monkeypatch.setattr(tenants.durable, "make_client", lambda: client)
    s = OpsSettings(litellm_base_url="http://litellm", litellm_master_key="sk-master")
    async with httpx.AsyncClient(transport=httpx.MockTransport(admin)) as c:
        done = await tenants.cleanup_guardrails(c, s)
    assert done.guardrails == 3
    assert client.deleted == ["platform.reconcile_guardrails"] and client.destroyed
