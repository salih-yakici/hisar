"""Sandbox kovası süpürmesi (ADR-042; M1 adım 6: sandbox modülünde) — sahte port'larla. Konuşmanın
çalışma alanı da (CAK) aynı kovada, kendi saklama süresiyle."""
import uuid
from datetime import timedelta

from hisar_core.limits import Limit
from modules.sandbox.workflows.objects import SandboxObjectSweep

T = uuid.uuid4()


class Objects:
    def __init__(self):
        self.asked, self.deleted = [], []

    async def expired(self, prefix, older_than):
        self.asked.append((prefix.split("/")[0], older_than))
        return [f"{prefix}eski"]

    async def delete(self, keys):
        self.deleted += keys


class Directory:
    def __init__(self, *ids):
        self.ids = list(ids) or [T]

    async def tenant_ids(self):
        return self.ids


class Limits:
    calls = 0

    async def effective(self, tenant_id):
        self.calls += 1
        if tenant_id == T and getattr(self, "fail", False):
            raise RuntimeError("kısıt okunamadı")
        return {Limit.CHAT_ATTACHMENT_RAW_TTL_H: 24, Limit.SANDBOX_OUTPUT_RETENTION_DAYS: 7,
                Limit.SANDBOX_WORKSPACE_TTL_MIN: 60}


async def test_sandbox_objects_expire_by_tenant_limits():
    """Ham ek 24 sa, üretilen dosya 7 gün, konuşmanın çalışma alanı kurumun dakikasıyla."""
    objects = Objects()
    assert await SandboxObjectSweep(Directory(), objects, Limits()).run() == 3
    assert objects.asked == [("attachments", timedelta(hours=24)), ("generated", timedelta(days=7)),
                             ("workspaces", timedelta(minutes=60))]
    assert objects.deleted == [f"attachments/{T}/eski", f"generated/{T}/eski", f"workspaces/{T}/eski"]


async def test_one_tenants_failure_does_not_stop_the_others():
    limits = Limits()
    limits.fail = True
    assert await SandboxObjectSweep(Directory(T, uuid.uuid4()), Objects(), limits).run() == 3 and limits.calls == 2
