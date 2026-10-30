"""M1 adım 3: sandbox oturumları agent-sandbox ile — kurumun alanı (şablon, kota, havuz), oturum servisi ve
Kubernetes adaptörü. Küme yok: sahte küme / sahte API; canlı deneme M1.md §7."""
import uuid

import pytest
from kubernetes_asyncio.client.exceptions import ApiException

from hisar_core.errors import AppError
from modules.sandbox.adapters.k8s_cluster import K8sSandboxCluster
from modules.sandbox.domain import k8s
from modules.sandbox.domain.spec import Limits
from modules.sandbox.services.agent_sessions import AgentSandboxSessions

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
    assert q == {"pods": "3", "limits.cpu": "3000m", "limits.memory": "768Mi", "persistentvolumeclaims": "0"}
    assert k8s.quota(T, LIM, 2, 1, workspaces=20)["spec"]["hard"]["persistentvolumeclaims"] == "20"
    other = Limits(1000, 512, 64, 64, 8, 300)
    assert k8s.template_name(LIM, IMAGES) != k8s.template_name(other, IMAGES)
    assert k8s.template_name(LIM, IMAGES) == k8s.warm_pool(T, LIM, IMAGES, 1)["metadata"]["name"]


class Cluster:
    def __init__(self, active=0):
        self.ensured, self.claims, self.files, self.active_n = [], {}, {}, active
        self.commands: list[str] = []
        self.result = (0, "tamam\n", "", False)
        self.states: dict = {}

    async def ensure(self, namespace, objects, keep):
        self.ensured.append((namespace, [o["kind"] for o in objects], keep))

    async def active(self, namespace):
        return self.active_n + sum(1 for ns, _ in self.claims.values() if ns == namespace)

    async def claim(self, namespace, pool, name, ttl_s, labels, env=None):
        if getattr(self, "full", False):
            raise AppError("sandbox_busy", 429, "kota")
        self.claims[name] = (namespace, pool)
        self.env = env
        self.states[name] = ("Running", labels)
        self.ttl = ttl_s

    def _check(self, namespace, name):
        if self.claims.get(name, (None,))[0] != namespace:
            raise AppError("sandbox_session_not_found", 404, "yok")

    async def run(self, namespace, name, command, timeout_s):
        self._check(namespace, name)
        self.commands.append(command)
        if command.startswith("stat "):
            path = command.split()[-1].removeprefix("/workspace/")
            return (0, f"{len(self.files[path])}\n", "", False) if path in self.files else (1, "", "yok", False)
        if command.startswith("find "):
            return 0, "".join(f"{len(d)}\t{p}\n" for p, d in self.files.items()), "", False
        return self.result

    async def write(self, namespace, name, path, data):
        self._check(namespace, name)
        self.files[path] = data

    async def read(self, namespace, name, path):
        self._check(namespace, name)
        return self.files.get(path)

    async def release(self, namespace, name):
        self.claims.pop(name, None)
        self.states.pop(name, None)

    async def state(self, namespace, name):
        return self.states.get(name)

    async def suspend(self, namespace, name, ttl_s):
        self.states[name] = ("Suspended", self.states[name][1])
        self.suspended = ttl_s

    async def resume(self, namespace, name, ttl_s, env):
        self.states[name] = ("Running", self.states[name][1])
        self.resumed = (ttl_s, env)


def _svc(cluster, max_output=100, max_file=1000):
    return AgentSandboxSessions(cluster, IMAGES, CAPS, max_output, max_file)


async def test_open_sets_up_tenant_space_once_and_respects_concurrency():
    cluster = Cluster()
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
    cluster = Cluster()
    svc, tenant = _svc(cluster), uuid.UUID(T)
    sid = (await svc.open(tenant, LIM, 1)).id
    r = await svc.exec(tenant, sid, ["python", "-c", "print('a b')"], None)
    assert r.exit_code == 0 and cluster.commands[-1] == "python -c 'print('\"'\"'a b'\"'\"')'"
    cluster.result = (0, "x" * 500, "", False)
    assert (await svc.exec(tenant, sid, ["true"], None)).truncated is True
    cluster.result = (137, "", "", False)
    assert "bellek" in (await svc.exec(tenant, sid, ["true"], None)).stderr
    assert await svc.put_files(tenant, sid, {"input/v.csv": b"a,b"}) == ["/workspace/input/v.csv"]
    assert cluster.files == {"input/v.csv": b"a,b"}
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

    async def list_namespaced_custom_object(self, group, version, namespace, plural):
        if plural == "sandboxclaims":
            return {"items": self.claims}
        return {"items": [{"metadata": {"name": n}} for k, n in self.existing if k == plural]}

    async def delete_namespaced_custom_object(self, group, version, namespace, plural, name):
        self.deleted.append((plural, name))


async def test_adapter_is_idempotent_prunes_old_templates_and_counts_live_claims():
    keep = k8s.template_name(LIM, IMAGES)
    api = Api(existing={("Namespace", k8s.namespace_of(T)), ("ResourceQuota", "sandbox"),
                        ("sandboxtemplates", keep), ("sandboxwarmpools", keep), ("sandboxtemplates", "py-eski"),
                        ("sandboxwarmpools", "py-eski")},
              claims=[{"metadata": {"name": "a"}}, {"metadata": {"name": "b", "deletionTimestamp": "2026-10-15"}}])
    cluster = K8sSandboxCluster(None, None, core=api, custom=api)
    objects = [k8s.namespace(T), k8s.quota(T, LIM, 1, 1), k8s.template(T, LIM, IMAGES),
               k8s.warm_pool(T, LIM, IMAGES, 1)]
    await cluster.ensure(k8s.namespace_of(T), objects, keep={keep})
    assert ("ResourceQuota", "application/merge-patch+json") in api.patched
    assert ("sandboxwarmpools", "application/merge-patch+json") in api.patched
    assert api.deleted == [("sandboxwarmpools", "py-eski"), ("sandboxtemplates", "py-eski")]   # önce havuz
    assert await cluster.active(k8s.namespace_of(T)) == 1                 # silinmekte olan sayılmaz


async def test_network_session_carries_signed_allowlist_and_uses_proxy_only_template():
    from modules.sandbox.domain.egress import verify
    from modules.sandbox.services.agent_sessions import Egress
    cluster = Cluster()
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
    cluster = Cluster()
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


async def test_workspace_session_is_suspended_after_run_and_resumed_next_time():
    from modules.sandbox.contract import WorkspaceSpec
    cluster = Cluster()
    svc, tenant, conv = _svc(cluster), uuid.UUID(T), uuid.uuid4()
    ws = WorkspaceSpec(conv, max_mb=100, ttl_s=86400, max_count=20)
    opened = await svc.open(tenant, LIM, 2, workspace=ws)
    assert opened.id == "w-" + conv.hex and opened.persistent
    kinds = cluster.ensured[0][1]
    assert kinds.count("SandboxTemplate") == 2                                   # geçici + kalıcı alanlı
    assert cluster.claims[opened.id][1] == k8s.template_name(LIM, IMAGES, workspace_mb=100)
    assert cluster.ttl == LIM.ttl_s                                              # açıkken: çalıştırma süresi
    with pytest.raises(AppError) as e:                                           # aynı konuşmada ikinci açılış
        await svc.open(tenant, LIM, 3, workspace=ws)
    assert e.value.code == "sandbox_busy"
    cluster.result = (0, "2048\t/workspace\n", "", False)
    await svc.close(tenant, opened.id)
    assert cluster.commands[-1] == "du -sk /workspace" and cluster.suspended == 86400
    assert cluster.states[opened.id][0] == "Suspended" and opened.id in cluster.claims    # disk kalır
    again = await svc.open(tenant, LIM, 2, workspace=ws)
    assert again.id == opened.id and cluster.resumed == (LIM.ttl_s, None)
    cluster.result = (0, f"{101 * 1024}\t/workspace\n", "", False)                # sınırı aştı: saklanmaz
    await svc.close(tenant, again.id)
    assert again.id not in cluster.claims and again.id not in cluster.states


async def test_workspace_quota_full_falls_back_to_a_transient_session():
    from modules.sandbox.contract import WorkspaceSpec
    cluster = Cluster()
    cluster.full = True
    svc = _svc(cluster)
    with pytest.raises(AppError):                       # geçici de dolu: hata yukarı
        await svc.open(uuid.UUID(T), LIM, 2, workspace=WorkspaceSpec(uuid.uuid4(), 100, 3600, 1))
    cluster.full = False
    original = cluster.claim

    async def ws_full(namespace, pool, name, ttl_s, labels, env=None):
        if name.startswith("w-"):
            raise AppError("sandbox_busy", 429, "kota")
        await original(namespace, pool, name, ttl_s, labels, env)
    cluster.claim = ws_full
    opened = await svc.open(uuid.UUID(T), LIM, 2, workspace=WorkspaceSpec(uuid.uuid4(), 100, 3600, 1))
    assert opened.id.startswith("s-") and not opened.persistent


def test_workspace_template_uses_a_persistent_claim_instead_of_memory():
    t = k8s.template(T, LIM, IMAGES, workspace_mb=100)
    assert t["metadata"]["name"].endswith("-ws")
    assert [v["name"] for v in t["spec"]["podTemplate"]["spec"]["volumes"]] == ["tmp", "bin"]
    (pvc,) = t["spec"]["volumeClaimTemplates"]
    assert pvc["metadata"]["name"] == "workspace" and pvc["spec"]["resources"]["requests"]["storage"] == "100Mi"
    assert k8s.variants(True, 100) == [(False, None), (False, 100), (True, None), (True, 100)]
    assert k8s.warm_pool(T, LIM, IMAGES, 0, workspace_mb=100)["spec"]["replicas"] == 0


async def test_adapter_suspend_and_resume_patch_the_sandbox_and_renew_the_claim():
    api = Api()
    box = {"metadata": {"name": "w-x"}, "spec": {"operatingMode": "Running", "podTemplate": {"spec": {
        "containers": [{"name": "sandbox", "env": [{"name": "HTTPS_PROXY", "value": "eski"}]}]}}},
        "status": {"conditions": [{"type": "Ready", "status": "True"}]}}
    claim = {"metadata": {"name": "w-x", "labels": {"a": "b"}}, "status": {"sandbox": {"name": "w-x"}}}
    bodies = []

    async def get(group, version, namespace, plural, name):
        return claim if plural == "sandboxclaims" else box

    async def patch(group, version, namespace, plural, name, body, _content_type=None):
        bodies.append((plural, body, _content_type))
    api.get_namespaced_custom_object, api.patch_namespaced_custom_object = get, patch

    class Sdk:
        async def get_sandbox(self, name, namespace, resolve_timeout=None):
            class S:
                async def close_connection(self):
                    pass
            return S()
    cluster = K8sSandboxCluster(None, Sdk(), core=api, custom=api)
    assert await cluster.state("ns", "w-x") == ("Running", {"a": "b"})
    await cluster.suspend("ns", "w-x", 3600)
    assert bodies[0] == ("sandboxes", {"spec": {"operatingMode": "Suspended"}}, "application/merge-patch+json")
    assert bodies[1][0] == "sandboxclaims" and bodies[1][1]["spec"]["lifecycle"]["shutdownPolicy"] == "Delete"
    bodies.clear()
    await cluster.resume("ns", "w-x", 300, {"HTTPS_PROXY": "yeni"})
    assert bodies[0][0] == "sandboxclaims"
    env = bodies[1][1]["spec"]["podTemplate"]["spec"]["containers"][0]["env"]
    assert bodies[1][1]["spec"]["operatingMode"] == "Running" and env == [{"name": "HTTPS_PROXY", "value": "yeni"}]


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
    cluster = Cluster()
    svc = AgentSandboxSessions(cluster, BROWSER_IMAGES, CAPS, 100, 1000, egress=Egress("10.43.200.53:3128", "s" * 40))
    opened = await svc.open(tenant, BIG, 2, ["form.firma.com.tr"], browser=True)
    assert opened.network and cluster.claims[opened.id][1] == k8s.template_name(BIG, BROWSER_IMAGES, True,
                                                                                  browser=True)
    assert cluster.env["HTTPS_PROXY"].startswith("http://hisar:")
    assert cluster.ensured[0][1].count("SandboxTemplate") == 3                  # ağsız, ağlı, tarayıcılı
    for domains, images, egress in ((None, BROWSER_IMAGES, True), (["a.com"], IMAGES, True),
                                    (["a.com"], BROWSER_IMAGES, False)):
        other = AgentSandboxSessions(Cluster(), images, CAPS, 100, 1000,
                                     egress=Egress("10.43.200.53:3128", "s" * 40) if egress else None)
        with pytest.raises(AppError) as exc:
            await other.open(tenant, BIG, 2, domains, browser=True)
        assert exc.value.code == "browser_unavailable"
    with pytest.raises(AppError):
        await svc.open(tenant, LIM, 2, ["a.com"], browser=True)               # sınır küçük


async def test_browser_url_resolves_the_tenants_pod_only():
    from modules.sandbox.services.agent_sessions import Egress
    cluster = Cluster()

    async def pod_ip(namespace, name):
        cluster._check(namespace, name)
        return "10.42.0.7"
    cluster.pod_ip = pod_ip
    svc = AgentSandboxSessions(cluster, BROWSER_IMAGES, CAPS, 100, 1000, egress=Egress("10.43.200.53:3128", "s" * 40))
    opened = await svc.open(uuid.UUID(T), BIG, 2, ["a.com"], browser=True)
    assert await svc.browser_url(uuid.UUID(T), opened.id) == "http://10.42.0.7:8931/mcp"
    with pytest.raises(AppError):
        await svc.browser_url(uuid.uuid4(), opened.id)                          # başka kurum: bulunmaz
