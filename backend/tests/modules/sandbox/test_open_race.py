"""Eşzamanlı açılışta açık alan sınırı (CAK adım 6 bulgusu): iki servis kopyası, ortak sahte küme. Sınırın dışında kalan
kendi claim'ini geri verir ve hemen `sandbox_busy` alır; pod kotasına takılıp hazır olmayı beklemez."""
import asyncio
import itertools
import logging
import random
import uuid
from collections import Counter

import pytest
from kubernetes_asyncio.client.exceptions import ApiException

from hisar_core.errors import AppError
from modules.sandbox.adapters import k8s_cluster
from modules.sandbox.adapters.k8s_cluster import K8sSandboxCluster
from modules.sandbox.domain import k8s
from modules.sandbox.services.agent_sessions import AgentSandboxSessions
from tests.modules.sandbox.test_agent_sandbox import CAPS, IMAGES, LIM


class Cluster:
    """Ortak küme: claim'ler oluşturulduğu saniyeyle; pod kotası dolunca claim hazır olmaz."""

    def __init__(self, pods: int) -> None:
        self.claims, self.pods, self.ticks = {}, pods, itertools.count()
        self.freed = asyncio.Condition()

    async def nothing(self, *args, **kw):
        return {"items": []}

    create_namespace = create_namespaced_resource_quota = create_namespaced_custom_object = nothing
    list_namespaced_custom_object = delete_sandbox = nothing

    async def list_cluster_custom_object(self, group, version, plural):
        await asyncio.sleep(random.uniform(0, 0.004))
        seen = [{"metadata": {"namespace": ns, "name": n, "creationTimestamp": at}}
                for (ns, n), at in self.claims.items()]
        await asyncio.sleep(random.uniform(0, 0.004))                       # yanıt yolda: görüntü eskiyebilir
        return {"items": seen}

    async def delete_namespaced_custom_object(self, group, version, namespace, plural, name):
        await asyncio.sleep(random.uniform(0, 0.004))
        if self.claims.pop((namespace, name), None) is None:
            raise ApiException(status=404)
        async with self.freed:
            self.freed.notify_all()

    async def create_sandbox(self, pool, namespace, *, claim_name, **kw):
        await asyncio.sleep(random.uniform(0, 0.004))
        # Saniye çözünürlüğü: birkaç claim aynı anı paylaşır, sıra addan gelir
        self.claims[(namespace, claim_name)] = f"2026-12-29T10:00:{next(self.ticks) // 5:02d}Z"
        async with self.freed:
            await self.freed.wait_for(lambda: sum(ns == namespace for ns, _ in self.claims) <= self.pods)


@pytest.fixture
def fast(monkeypatch):
    monkeypatch.setattr(k8s_cluster, "SETTLE_POLL_S", 0.002, raising=False)
    monkeypatch.setattr(k8s_cluster, "SETTLE_S", 0.5, raising=False)


def replicas(cluster, **kw):
    return [AgentSandboxSessions(K8sSandboxCluster(None, cluster, ready_timeout_s=5, core=cluster, custom=cluster),
                                 IMAGES, CAPS, 100, 1000, **kw) for _ in range(2)]


async def burst(services, tenants, concurrency):
    """Aynı anda, kopyalara sırayla dağılan açılışlar: açılan sayısı ve ötekilerin hata kodları."""
    done = await asyncio.gather(*(services[i % 2].open(t, LIM, concurrency) for i, t in enumerate(tenants)),
                                return_exceptions=True)
    errors = [e for e in done if isinstance(e, BaseException)]
    assert all(isinstance(e, AppError) for e in errors), errors
    return len(done) - len(errors), Counter(e.code for e in errors)


@pytest.mark.parametrize("seed", range(5))
async def test_burst_never_passes_the_tenant_share_and_the_rest_are_told_busy(fast, caplog, seed):
    random.seed(seed)
    tenant = uuid.uuid4()
    cluster = Cluster(pods=int(k8s.quota(str(tenant), LIM, 36, 1)["spec"]["hard"]["pods"]))
    assert cluster.pods == 45                                                # kota 37. alanı kesmez, yeniden sayım keser
    services = replicas(cluster)
    cluster.claims = {(k8s.namespace_of(str(tenant)), f"s-{i:024d}"): "2026-12-29T09:00:00Z" for i in range(33)}
    with caplog.at_level(logging.INFO):
        opened, errors = await burst(services, [tenant] * 8, 36)
    assert set(errors) == {"sandbox_busy"} and opened + errors["sandbox_busy"] == 8
    assert 1 <= opened <= 3 and len(cluster.claims) == 33 + opened           # geri verilenin claim'i kalmaz
    assert "sandbox.open_failed" not in [r.message for r in caplog.records]
    again, _ = await burst(services, [tenant] * 8, 36)                       # sıraya dönen boş yeri doldurur
    third, _ = await burst(services, [tenant] * 8, 36)
    assert opened + again + third == 3 and len(cluster.claims) == 36


@pytest.mark.parametrize("seed", range(5))
async def test_burst_of_many_tenants_never_passes_the_platform_ceiling(fast, seed):
    random.seed(seed)
    cluster = Cluster(pods=7)
    services = replicas(cluster, open_max=12)
    opened, errors = await burst(services, [uuid.uuid4() for _ in range(24)], 6)
    assert set(errors) == {"sandbox_busy"} and 1 <= opened <= 12 and len(cluster.claims) == opened


async def test_claim_that_is_seen_late_gives_back_instead_of_passing_the_limit(fast):
    """Aynı saniyede adı öne düşen geç claim: yerini almış olanı görür, süre dolunca geri verir."""
    cluster = Cluster(pods=3)
    space = K8sSandboxCluster(None, cluster, ready_timeout_s=1, core=cluster, custom=cluster)
    cluster.claims = {("ns", "s-m"): "2026-12-29T10:00:00Z", ("ns", "s-z"): "2026-12-29T10:00:00Z"}
    with pytest.raises(k8s_cluster.SpaceFullError) as exc:
        await space.claim("ns", "havuz", "s-a", 90, {}, k8s_cluster.Room(2, 9))
    assert exc.value.scope == "tenant" and ("ns", "s-a") not in cluster.claims


async def test_open_is_refused_and_the_claim_released_when_the_recount_cannot_read_the_cluster(fast):
    """Sayılamayan alan açılmış sayılmaz: kota 45 pod'a izin verse de sınır doğrulanmadan yer alınmaz."""
    cluster = Cluster(pods=45)
    listed = cluster.list_cluster_custom_object

    async def breaks_after_the_claim(*args):
        found = await listed(*args)
        if cluster.claims:
            raise ApiException(status=500)
        return found
    cluster.list_cluster_custom_object = breaks_after_the_claim
    with pytest.raises(AppError) as exc:
        await replicas(cluster)[0].open(uuid.uuid4(), LIM, 36)
    assert exc.value.code == "sandbox_unavailable" and cluster.claims == {}
