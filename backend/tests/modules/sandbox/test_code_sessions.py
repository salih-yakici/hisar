"""Kod oturumunun açılış hatası, ömrü ve kapanışı (CAK): sahte küme / sahte API ile."""
import asyncio
import logging
import uuid
from datetime import UTC, datetime, timedelta

import pytest
import uvicorn
from k8s_agent_sandbox.exceptions import SandboxClaimFailedError, SandboxError, SandboxNotReadyError
from kubernetes_asyncio.client.exceptions import ApiException

from apps.agent_service.config import AgentSettings
from apps.agent_service.wiring.infra import sandbox_http
from hisar_core.errors import AppError
from modules.sandbox.adapters.k8s_cluster import K8sSandboxCluster
from modules.sandbox.domain.spec import Room
from modules.sandbox.services.agent_sessions import AgentSandboxSessions
from tests.contracts.sandbox.fakes import FakeSandboxCluster
from tests.modules.sandbox.test_agent_sandbox import CAPS, IMAGES, LIM

T = uuid.uuid4()
ROOM = Room(9, 9)
SECRET = "musteri-verisi.xlsx"


class Api:
    """Sahte CustomObjectsApi: tek claim."""

    def __init__(self, claim=None, delete_status=None):
        self.claim_, self.delete_status, self.deleted, self.patched = claim, delete_status, [], []

    async def get_namespaced_custom_object(self, group, version, namespace, plural, name):
        if self.claim_ is None or plural != "sandboxclaims":
            raise ApiException(status=404)
        return self.claim_

    async def list_cluster_custom_object(self, group, version, plural):
        return {"items": []}

    async def delete_namespaced_custom_object(self, group, version, namespace, plural, name):
        if self.delete_status:
            raise ApiException(status=self.delete_status)
        self.deleted.append((plural, name))

    async def patch_namespaced_custom_object(self, group, version, namespace, plural, name, body, _content_type=None):
        if self.claim_ is None:
            raise ApiException(status=404)
        self.patched.append(body)


class Sdk:
    def __init__(self, error=None):
        self.error = error

    async def create_sandbox(self, *args, **kw):
        if self.error is None:
            await asyncio.sleep(60)
        raise self.error

    async def delete_sandbox(self, name, namespace):
        pass


@pytest.mark.parametrize(("error", "reason"), [
    (SandboxNotReadyError(SECRET), "not_ready"), (SandboxClaimFailedError(SECRET), "claim_failed"),
    (SandboxError(SECRET), "error"), (ApiException(status=500), "api_error")])
async def test_failed_open_is_logged_released_and_reported_as_unreachable(caplog, error, reason):
    api = Api()
    with caplog.at_level(logging.INFO), pytest.raises(AppError) as exc:
        await K8sSandboxCluster(None, Sdk(error), core=api, custom=api).claim("ns", "havuz", "s-1", 90, {}, ROOM)
    assert (exc.value.code, exc.value.message) == ("sandbox_unavailable", "Kod çalıştırma ortamına ulaşılamadı")
    assert api.deleted == [("sandboxclaims", "s-1")]
    (record,) = [r for r in caplog.records if r.message == "sandbox.open_failed"]
    assert record.reason == reason and record.open_ms >= 0 and SECRET not in str(vars(record))


async def test_never_ready_unexpected_and_cancelled_opens_also_release_the_claim(caplog):
    api = Api()
    with pytest.raises(AppError) as exc:                                     # hazır olmadı: süre bizde dolar
        await K8sSandboxCluster(None, Sdk(), ready_timeout_s=0.01, core=api, custom=api).claim("ns", "h", "s-1", 90, {}, ROOM)
    assert exc.value.code == "sandbox_unavailable"
    with pytest.raises(ValueError):
        await K8sSandboxCluster(None, Sdk(ValueError()), core=api, custom=api).claim("ns", "h", "s-2", 90, {}, ROOM)
    task = asyncio.create_task(K8sSandboxCluster(None, Sdk(), core=api, custom=api).claim("ns", "h", "s-3", 90, {}, ROOM))
    await asyncio.sleep(0)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert [n for _, n in api.deleted] == ["s-1", "s-2", "s-3"]
    assert [r.reason for r in caplog.records if r.message == "sandbox.open_failed"] == [
        "not_ready", "error", "cancelled"]


async def test_release_failure_is_reported_and_a_missing_claim_is_quiet():
    await K8sSandboxCluster(None, Sdk(), core=None, custom=Api(delete_status=404)).release("ns", "s-1")
    with pytest.raises(AppError) as exc:
        await K8sSandboxCluster(None, Sdk(), core=None, custom=Api(delete_status=500)).release("ns", "s-1")
    assert exc.value.code == "sandbox_unavailable"


async def test_age_counts_from_creation_and_dead_claims_have_none():
    def claim(shutdown_s, **meta):
        stamp = datetime.now(UTC)
        return {"metadata": {"creationTimestamp": f"{stamp - timedelta(seconds=100):%Y-%m-%dT%H:%M:%SZ}", **meta},
                "spec": {"lifecycle": {"shutdownTime": f"{stamp + timedelta(seconds=shutdown_s):%Y-%m-%dT%H:%M:%SZ}"}}}

    async def age(c):
        return await K8sSandboxCluster(None, None, core=None, custom=Api(c)).age_s("ns", "s-1")
    assert 99 <= await age(claim(60)) <= 102
    assert await age(claim(-5)) is None and await age(None) is None
    assert await age(claim(60, deletionTimestamp="2026-12-29T00:00:00Z")) is None
    with pytest.raises(AppError) as exc:                                     # yaş okunduktan sonra silindi
        await K8sSandboxCluster(None, None, core=None, custom=Api()).renew("ns", "s-1", 90)
    assert exc.value.code == "sandbox_session_not_found"


async def test_code_session_life_is_short_renewed_and_capped():
    """Ömür 90 sn; yenileme süreyi uzatır, açılıştan `code_life_s` sonrasına geçemez, dolunca reddedilir (Y1)."""
    cluster = FakeSandboxCluster()
    svc = AgentSandboxSessions(cluster, IMAGES, CAPS, 100, 1000, code_life_s=3000)
    opened = await svc.open(T, LIM, 2)
    assert cluster.ttl == 90
    for age, ttl in ((15, 90), (2950, 50)):
        cluster.ages[opened.id] = age
        await svc.renew(T, opened.id)
        assert cluster.ttl == ttl
    for age in (3000, None):                                                 # tavan doldu · siliniyor
        cluster.ages[opened.id] = age
        with pytest.raises(AppError) as exc:
            await svc.renew(T, opened.id)
        assert exc.value.code == "sandbox_session_not_found" and cluster.ttl == 50


async def test_client_drops_idle_connections_before_the_server_does():
    """İki taraf aynı anda bırakırsa istek kapanan bağlantıya yazılır: `ReadError` (yerelde 800 istekte 87)."""
    async with sandbox_http(AgentSettings()) as client:
        idle_s = client._transport._pool._keepalive_expiry
    assert idle_s < uvicorn.Config("app").timeout_keep_alive
