"""M1 adım 3: sandbox oturumları agent-sandbox ile — kurumun alanı (şablon, kota, havuz), oturum servisi ve
Kubernetes adaptörü. Küme yok: sahte küme / sahte API; canlı deneme M1.md §7."""
import logging
import uuid

import httpx
import pytest
from kubernetes_asyncio.client.exceptions import ApiException

from apps.sandbox_service.main import create_app
from hisar_core.errors import AppError
from hisar_core.job_token import JOB_TOKEN_HEADER
from hisar_core.service_token import SERVICE_TOKEN_HEADER
from modules.sandbox.adapters.k8s_cluster import K8sSandboxCluster
from modules.sandbox.domain import k8s
from modules.sandbox.domain.spec import Limits
from modules.sandbox.services.agent_sessions import AgentSandboxSessions
from tests.contracts.sandbox.fakes import FakeSandboxCluster
from tests.core.test_job_token import TENANT, jobs, verifier

T = str(uuid.uuid4())
LIM = Limits(1000, 256, 64, 64, 8, 300)
CAPS = Limits(2000, 2048, 256, 1024, 300, 1800)
IMAGES = k8s.Images("hisar-sandbox:2", "hisar-sandboxd:v1.0.6")


def test_template_keeps_todays_sandbox_rules():
    t = k8s.template(T, LIM, IMAGES)
    pod = t["spec"]["podTemplate"]["spec"]
    box = pod["containers"][0]
    assert pod["automountServiceAccountToken"] is False and pod["shareProcessNamespace"] is True
    assert pod["securityContext"]["runAsNonRoot"] is True and pod["securityContext"]["runAsUser"] == 10001
    for c in (box, pod["initContainers"][0]):
        assert c["securityContext"] == {"allowPrivilegeEscalation": False, "readOnlyRootFilesystem": True,
                                        "capabilities": {"drop": ["ALL"]}}
        assert "limits" in c["resources"]                            # kota her konteynerde sınır ister
    assert box["command"][0] == f"{k8s.BIN}/sandboxd" and box["resources"]["limits"]["memory"] == "256Mi"
    policy = t["spec"]["networkPolicy"]
    assert policy["egress"] == [] and policy["ingress"][0]["from"][0]["podSelector"]["matchLabels"] == k8s.SERVICE_POD
    assert "runtimeClassName" not in pod
    gvisor = k8s.template(T, LIM, k8s.Images("a", "b", "gvisor"))["spec"]["podTemplate"]["spec"]
    assert gvisor["runtimeClassName"] == "gvisor"


def test_names_quota_and_limits_change_make_a_new_template():
    assert k8s.namespace_of(T) == "kurum-" + T.replace("-", "") and len(k8s.namespace_of(T)) <= 63
    assert k8s.namespace(T)["metadata"]["labels"] == {k8s.TENANT_LABEL: T,
                                                      "pod-security.kubernetes.io/enforce": "restricted"}
    q = k8s.quota(T, LIM, concurrency=2, pool=1)["spec"]["hard"]
    assert q == {"pods": "11", "limits.cpu": "11000m", "limits.memory": "2816Mi", "persistentvolumeclaims": "0"}
    other = Limits(1000, 512, 64, 64, 8, 300)
    assert k8s.template_name(LIM, IMAGES) != k8s.template_name(other, IMAGES)
    assert k8s.template_name(LIM, IMAGES) == k8s.warm_pool(T, LIM, IMAGES, 1)["metadata"]["name"]


def test_copy_step_has_room_for_sandboxd_and_its_limit_is_part_of_the_template_name(monkeypatch):
    """37,6 MB'lık ikili 32 Mi ile kopyalanırken çekirdek adımı öldürüyordu. Aynı adlı şablon kümede güncellenmediği
    için sınır ada da girer: var olan kurumlar da yeni şablonu alır. Kota pod'un en büyüğünü sayar, değişmez."""
    pod = k8s.template(T, LIM, IMAGES)["spec"]["podTemplate"]["spec"]
    assert pod["initContainers"][0]["resources"]["limits"]["memory"] == "64Mi"
    assert LIM.memory_mb >= k8s.COPY_MB
    name = k8s.template_name(LIM, IMAGES)
    monkeypatch.setattr(k8s, "COPY_MB", 32)
    assert k8s.template_name(LIM, IMAGES) != name


def _svc(cluster, max_output=100, max_file=1000):
    return AgentSandboxSessions(cluster, IMAGES, CAPS, max_output, max_file)


async def test_open_sets_up_tenant_space_once_and_respects_concurrency():
    cluster = FakeSandboxCluster()
    svc, tenant = _svc(cluster), uuid.UUID(T)
    s1 = await svc.open(tenant, LIM, concurrency=2)
    await svc.open(tenant, LIM, concurrency=2)
    assert len(cluster.ensured) == 1 and cluster.ensured[0][1] == ["Namespace", "ResourceQuota", "SandboxTemplate",
                                                                   "SandboxWarmPool"]
    assert s1.id.startswith("s-") and not s1.network
    with pytest.raises(AppError) as e:
        await svc.open(tenant, LIM, concurrency=2)
    assert e.value.code == "sandbox_busy"
    await svc.close(tenant, s1.id)
    await svc.open(tenant, LIM, concurrency=2)                            # kapanınca yer açılır


async def test_exec_files_list_and_tenant_isolation():
    cluster = FakeSandboxCluster()
    svc, tenant = _svc(cluster), uuid.UUID(T)
    sid = (await svc.open(tenant, LIM, 1)).id
    r = await svc.exec(tenant, sid, ["python", "-c", "print('a b')"], None)
    assert r.exit_code == 0 and cluster.commands[-1] == "python -c 'print('\"'\"'a b'\"'\"')'"
    cluster.result = (0, "x" * 500, "", False)
    assert (await svc.exec(tenant, sid, ["true"], None)).truncated is True
    cluster.result = (137, "", "", False)
    assert "bellek" in (await svc.exec(tenant, sid, ["true"], None)).stderr
    assert await svc.put_files(tenant, sid, {"input/v.csv": b"a,b"}) == ["/workspace/input/v.csv"]
    assert cluster.files[sid] == {"input/v.csv": b"a,b"}
    assert await svc.get_file(tenant, sid, "input/v.csv") == b"a,b" and await svc.get_file(tenant, sid, "yok") is None
    assert await svc.list_files(tenant, sid, ".") == [("input/v.csv", 3)]
    with pytest.raises(AppError) as e:
        await svc.put_files(tenant, sid, {"b.bin": b"x" * 2000})
    assert e.value.code == "sandbox_file_too_large"
    with pytest.raises(AppError) as e:
        await svc.put_files(tenant, sid, {"../etc/x": b""})
    assert e.value.code == "validation_error"
    for bad_tenant, bad_id in ((uuid.uuid4(), sid), (tenant, "s-yok"), (tenant, "baska-bir-ad")):
        with pytest.raises(AppError) as e:
            await svc.exec(bad_tenant, bad_id, ["id"], None)
        assert e.value.code == "sandbox_session_not_found"


class Api:
    """Sahte CoreV1Api + CustomObjectsApi: var olan nesnede 409, patch'in içerik türü kaydedilir."""

    def __init__(self, existing=(), claims=()):
        self.existing, self.patched, self.deleted, self.claims = set(existing), [], [], list(claims)

    async def _create(self, kind, name):
        if (kind, name) in self.existing:
            raise ApiException(status=409)
        self.existing.add((kind, name))

    async def create_namespace(self, obj):
        await self._create("Namespace", obj["metadata"]["name"])

    async def create_namespaced_resource_quota(self, namespace, obj):
        await self._create("ResourceQuota", obj["metadata"]["name"])

    async def patch_namespaced_resource_quota(self, name, namespace, body, _content_type=None):
        self.patched.append(("ResourceQuota", _content_type))

    async def create_namespaced_custom_object(self, group, version, namespace, plural, obj):
        await self._create(plural, obj["metadata"]["name"])

    async def patch_namespaced_custom_object(self, group, version, namespace, plural, name, body, _content_type=None):
        self.patched.append((plural, _content_type))

    async def list_cluster_custom_object(self, group, version, plural):
        assert plural == "sandboxclaims"
        return {"items": self.claims}

    async def list_namespaced_custom_object(self, group, version, namespace, plural):
        return {"items": [{"metadata": {"name": n}} for k, n in self.existing if k == plural]}

    async def delete_namespaced_custom_object(self, group, version, namespace, plural, name):
        self.deleted.append((plural, name))


async def test_adapter_is_idempotent_prunes_old_templates_and_counts_live_claims():
    keep = k8s.template_name(LIM, IMAGES)
    api = Api(existing={("Namespace", k8s.namespace_of(T)), ("ResourceQuota", "sandbox"),
                        ("sandboxtemplates", keep), ("sandboxwarmpools", keep), ("sandboxtemplates", "py-eski"),
                        ("sandboxwarmpools", "py-eski")},
              claims=[{"metadata": {"namespace": ns, "name": name, **meta}} for ns, name, meta in (
                  (k8s.namespace_of(T), "s-1", {}), (k8s.namespace_of(T), "s-2", {"deletionTimestamp": "2026-10-15"}),
                  (k8s.namespace_of(T), "w-eski", {}), ("kurum-baska", "b-1", {}))])
    cluster = K8sSandboxCluster(None, None, core=api, custom=api)
    objects = [k8s.namespace(T), k8s.quota(T, LIM, 1, 1), k8s.template(T, LIM, IMAGES),
               k8s.warm_pool(T, LIM, IMAGES, 1)]
    await cluster.ensure(k8s.namespace_of(T), objects, keep={keep})
    assert ("ResourceQuota", "application/merge-patch+json") in api.patched
    assert ("sandboxwarmpools", "application/merge-patch+json") in api.patched
    assert api.deleted == [("sandboxwarmpools", "py-eski"), ("sandboxtemplates", "py-eski")]   # önce havuz
    # (kurum, bütün kurumlar): silinmekte olan ve eski sürümün diskli alanı (`w-`) sayılmaz
    assert await cluster.active(k8s.namespace_of(T)) == (1, 2)


async def test_network_session_carries_signed_allowlist_and_uses_proxy_only_template():
    from modules.sandbox.domain.egress import verify
    from modules.sandbox.services.agent_sessions import Egress
    cluster = FakeSandboxCluster()
    svc = AgentSandboxSessions(cluster, IMAGES, CAPS, 100, 1000, egress=Egress("10.43.200.53:3128", "s" * 40),
                               clock=lambda: 1_000_000)
    tenant = uuid.UUID(T)
    opened = await svc.open(tenant, LIM, 2, ["pypi.org", "*.firma.com.tr"])
    assert opened.network is True and svc.egress_available
    kinds = cluster.ensured[0][1]
    assert kinds.count("SandboxTemplate") == 2 and kinds.count("SandboxWarmPool") == 2
    assert cluster.claims[opened.id][1] == k8s.template_name(LIM, IMAGES, network=True)
    proxy = cluster.env["HTTPS_PROXY"]
    assert proxy.startswith("http://hisar:") and proxy.endswith("@10.43.200.53:3128") and cluster.env["NO_PROXY"] == ""
    grant = verify("s" * 40, proxy.split(":")[2].split("@")[0], now=1_000_000)
    assert grant.domains == ("pypi.org", "*.firma.com.tr") and grant.expires == 1_000_000 + LIM.ttl_s + 60
    plain = await svc.open(tenant, LIM, 2)                           # izin listesi yoksa ağsız, havuzdan
    assert not plain.network and cluster.env is None
    assert cluster.claims[plain.id][1] == k8s.template_name(LIM, IMAGES)


async def test_without_proxy_sessions_stay_offline():
    cluster = FakeSandboxCluster()
    opened = await _svc(cluster).open(uuid.UUID(T), LIM, 1, ["pypi.org"])
    assert not opened.network and cluster.env is None
    assert cluster.ensured[0][1].count("SandboxTemplate") == 1          # ağlı şablon kurulmaz


def test_network_template_allows_only_the_proxy_and_claim_env():
    t = k8s.template(T, LIM, IMAGES, network=True)
    (rule,) = t["spec"]["networkPolicy"]["egress"]
    assert rule["to"][0]["podSelector"]["matchLabels"] == k8s.EGRESS_POD and rule["ports"] == [
        {"port": k8s.EGRESS_PORT, "protocol": "TCP"}]
    assert t["spec"]["envVarsInjectionPolicy"] == "Allowed"
    assert "envVarsInjectionPolicy" not in k8s.template(T, LIM, IMAGES)["spec"]      # ağsızda ortam enjeksiyonu yok
    assert k8s.warm_pool(T, LIM, IMAGES, 0, network=True)["spec"]["replicas"] == 0


def test_every_template_keeps_its_files_in_size_limited_memory():
    """Kalıcı disk yok (CAK, ADR-065 eki): `/workspace` her şablonda boyut sınırlı bellek."""
    for t in (k8s.template(T, LIM, IMAGES), k8s.template(T, LIM, IMAGES, network=True),
              k8s.template(T, BIG, BROWSER_IMAGES, network=True, browser=True)):
        volume = next(v for v in t["spec"]["podTemplate"]["spec"]["volumes"] if v["name"] == "workspace")
        assert volume["emptyDir"]["medium"] == "Memory" and volume["emptyDir"]["sizeLimit"].endswith("Mi")
        assert "volumeClaimTemplates" not in t["spec"]


async def test_quota_uses_the_reduced_value_and_a_full_platform_is_logged_with_its_own_scope(caplog):
    """`ResourceQuota` istenen 50'den değil kısılmış 36'dan (+ hazır havuz + geçiş payı); dolan sınır günlükte ayrı
    (Y2). Kota 45 pod'a izin verse de 37. alan ve platformda 73. alan açılmaz."""
    cluster = FakeSandboxCluster()
    svc = _svc(cluster)
    with caplog.at_level(logging.INFO):
        for tenant in (uuid.UUID(T), uuid.uuid4()):
            for _ in range(36):
                await svc.open(tenant, LIM, 50)
            assert cluster.objects[1]["spec"]["hard"]["pods"] == "45"
            with pytest.raises(AppError) as exc:
                await svc.open(tenant, LIM, 50)
            assert exc.value.code == "sandbox_busy"
        with pytest.raises(AppError) as exc:
            await svc.open(uuid.uuid4(), LIM, 50)
        assert exc.value.code == "sandbox_busy" and len(cluster.claims) == 72
    assert [r.scope for r in caplog.records if r.message == "sandbox.full"] == ["tenant", "platform", "platform"]


async def test_old_callers_workspace_field_is_ignored_and_old_disk_sessions_are_unknown():
    """Güncelleme anı: eski agent-service `workspace` alanı yollar (reddedilmez), eski `w-` kimliği bulunmaz."""
    app = create_app()
    app.state.service_tokens, app.state.job_tokens = {"agent-service": "t" * 32}, verifier()
    app.state.sessions = _svc(FakeSandboxCluster())
    headers = {SERVICE_TOKEN_HEADER: "t" * 32, JOB_TOKEN_HEADER: await jobs().for_tenant(TENANT)}
    old = {"limits": LIM.__dict__, "concurrency": 2,
           "workspace": {"id": str(uuid.uuid4()), "max_mb": 100, "ttl_s": 3600, "max_count": 20}}
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://s") as c:
        r = await c.post("/v1/sessions", json=old, headers=headers)
        assert r.status_code == 201 and r.json()["id"].startswith("s-") and "persistent" not in r.json()
        r = await c.post(f"/v1/sessions/w-{uuid.uuid4().hex}/exec", json={"argv": ["ls"]}, headers=headers)
        assert (r.status_code, r.json()["error"]["code"]) == (404, "sandbox_session_not_found")


BIG = Limits(1000, 1024, 64, 64, 8, 300)
BROWSER_IMAGES = k8s.Images("hisar-sandbox:2", "hisar-sandboxd:v1.0.6", browser="hisar-sandbox-browser:1")


def test_browser_template_adds_isolated_playwright_container_within_the_tenant_limit():
    """TA: sandboxd'nin yanında tarayıcı; aynı güvenlik bağlamı, pod toplamı kurumun sınırı, port yalnızca
    sandbox-service'e, çıkış yalnızca vekile; ağsız ya da küçük sınırla kurulmaz."""
    t = k8s.template(T, BIG, BROWSER_IMAGES, network=True, browser=True)
    browser, box = t["spec"]["podTemplate"]["spec"]["containers"]          # vekil ortamı ilk konteynere
    assert browser["image"] == "hisar-sandbox-browser:1" and browser["securityContext"] == box["securityContext"]
    assert browser["securityContext"]["readOnlyRootFilesystem"] and browser["securityContext"]["capabilities"] == {
        "drop": ["ALL"]}
    mem = int(box["resources"]["limits"]["memory"][:-2]) + int(browser["resources"]["limits"]["memory"][:-2])
    cpu = int(box["resources"]["limits"]["cpu"][:-1]) + int(browser["resources"]["limits"]["cpu"][:-1])
    assert (mem, cpu) == (BIG.memory_mb, BIG.cpu_millis)
    assert browser["readinessProbe"]["tcpSocket"] == {"port": k8s.BROWSER_PORT}     # TH: MCP dinleyince hazır
    (ingress,) = t["spec"]["networkPolicy"]["ingress"]
    assert {"port": k8s.BROWSER_PORT, "protocol": "TCP"} in ingress["ports"]
    assert ingress["from"][0]["podSelector"]["matchLabels"] == k8s.SERVICE_POD
    (egress,) = t["spec"]["networkPolicy"]["egress"]
    assert egress["ports"] == [{"port": k8s.EGRESS_PORT, "protocol": "TCP"}]
    assert t["metadata"]["name"].endswith("-net-br") and "automountServiceAccountToken" in t["spec"]["podTemplate"][
        "spec"]
    with pytest.raises(ValueError):
        k8s.template(T, BIG, BROWSER_IMAGES, network=False, browser=True)
    with pytest.raises(ValueError):
        k8s.template(T, LIM, BROWSER_IMAGES, network=True, browser=True)          # 256 MiB: Chromium sığmaz


async def test_browser_session_needs_allowlist_proxy_and_image():
    from modules.sandbox.services.agent_sessions import Egress
    tenant = uuid.UUID(T)
    cluster = FakeSandboxCluster()
    svc = AgentSandboxSessions(cluster, BROWSER_IMAGES, CAPS, 100, 1000, egress=Egress("10.43.200.53:3128", "s" * 40))
    opened = await svc.open(tenant, BIG, 2, ["form.firma.com.tr"], browser=True)
    assert opened.network and cluster.claims[opened.id][1] == k8s.template_name(BIG, BROWSER_IMAGES, network=True,
                                                                                  browser=True)
    assert cluster.env["HTTPS_PROXY"].startswith("http://hisar:")
    assert cluster.ensured[0][1].count("SandboxTemplate") == 3                  # ağsız, ağlı, tarayıcılı
    for domains, images, egress, code in ((None, BROWSER_IMAGES, True, "browser_not_configured"),
                                          (["a.com"], IMAGES, True, "browser_disabled"),
                                          (["a.com"], BROWSER_IMAGES, False, "browser_disabled")):
        other = AgentSandboxSessions(FakeSandboxCluster(), images, CAPS, 100, 1000,
                                     egress=Egress("10.43.200.53:3128", "s" * 40) if egress else None)
        with pytest.raises(AppError) as exc:
            await other.open(tenant, BIG, 2, domains, browser=True)
        assert exc.value.code == code
    with pytest.raises(AppError):
        await svc.open(tenant, LIM, 2, ["a.com"], browser=True)               # sınır küçük


async def test_browser_url_resolves_the_tenants_pod_only():
    from modules.sandbox.services.agent_sessions import Egress
    cluster = FakeSandboxCluster()

    async def pod_ip(namespace, name):
        cluster._check(namespace, name)
        return "10.42.0.7"
    cluster.pod_ip = pod_ip
    svc = AgentSandboxSessions(cluster, BROWSER_IMAGES, CAPS, 100, 1000, egress=Egress("10.43.200.53:3128", "s" * 40))
    opened = await svc.open(uuid.UUID(T), BIG, 2, ["a.com"], browser=True)
    assert await svc.browser_url(uuid.UUID(T), opened.id) == "http://10.42.0.7:8931/mcp"
    with pytest.raises(AppError):
        await svc.browser_url(uuid.uuid4(), opened.id)                          # başka kurum: bulunmaz
