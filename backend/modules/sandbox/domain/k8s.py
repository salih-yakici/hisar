"""Kurumun sandbox alanı Kubernetes'te (M1 adım 3): namespace, kota, şablon ve hazır havuz nesneleri. Saf; IO yok.

Kurallar bugünkü Docker sandbox'ıyla aynı (ADR-042, `spec.py`): kök değil (10001), kök dosya sistemi salt okunur,
yazılabilir yalnızca /workspace ve /tmp (bellekte, boyutlu), yetkiler düşük, yükseltme yok, servis hesabı jetonu yok.
Kubernetes'e özgü: Pod Security `restricted` namespace'te zorunlu (ValidatingAdmissionPolicy), zombileri pause toplar
(`shareProcessNamespace`), ağ politikası şablonda (giriş yalnızca sandbox-service'ten `sandboxd`'ye, çıkış yok),
`sandboxd` initContainer ile ikili olarak girer. Süreç sınırı düğümde (`podPidsLimit`; Kubernetes pod başına vermez).
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass

from modules.sandbox.domain.spec import USER, WORKSPACE, Limits

EXT = "extensions.agents.x-k8s.io/v1beta1"
TENANT_LABEL = "hisar.io/tenant"
SERVICE_ROLE = {"hisar.io/role": "sandbox-service"}        # sandbox-service'in namespace etiketi
SERVICE_POD = {"app": "sandbox-service"}                    # ve pod etiketi (sandboxd'ye yalnızca o bağlanır)
EGRESS_ROLE = {"hisar.io/role": "egress"}                   # çıkış vekilinin namespace etiketi (M1 adım 4)
EGRESS_POD = {"app": "sandbox-egress"}
EGRESS_PORT = 3128
WORKLOAD_PRIORITY = "hisar-sandbox-workload"                # infra/sandbox/k8s/hisar-base.yaml
SANDBOXD_PORTS = (8080, 9090)                                # REST (dosya) + gRPC (komut)
BROWSER_PORT = 8931                                          # tarayıcılı pod: Playwright MCP (TA, ADR-078)
BROWSER_SANDBOXD = (200, 128)                                # tarayıcılı pod'da sandboxd'nin payı (mCPU, MiB)
BROWSER_MIN = (500, 768)                                     # tarayıcılı oturumun en az CPU / belleği (Chromium)
BIN = "/hisar-bin"
_SECURE = {"allowPrivilegeEscalation": False, "readOnlyRootFilesystem": True, "capabilities": {"drop": ["ALL"]}}
_UID = int(USER.split(":")[0])


@dataclass(frozen=True)
class Images:
    sandbox: str
    sandboxd: str
    runtime_class: str | None = None          # gvisor (sunucu); None = runc (yalnızca yerel geliştirme)
    browser: str | None = None                # Playwright MCP imajı (TA); None = tarayıcılı şablon kurulmaz
    pull_policy: str = "Never"                # imajlar kümenin containerd'sine yüklenir (make sandbox-cluster-images)


def namespace_of(tenant_id: str) -> str:
    """Kurum → namespace: `kurum-<kimlik, tiresiz>` (ValidatingAdmissionPolicy yalnızca `kurum-*`e izin verir)."""
    return "kurum-" + tenant_id.replace("-", "")


def namespace(tenant_id: str) -> dict:
    return {"apiVersion": "v1", "kind": "Namespace",
            "metadata": {"name": namespace_of(tenant_id),
                         "labels": {TENANT_LABEL: tenant_id, "pod-security.kubernetes.io/enforce": "restricted"}}}


def template_name(limits: Limits, images: Images, network: bool = False, workspace_mb: int | None = None,  # noqa: FBT001, FBT002 DZ2 taban (ADR-094)
                  browser: bool = False) -> str:  # noqa: FBT001, FBT002 DZ2 taban (ADR-094)
    """Sınırlar ve imajlar değişince yeni şablon (ve havuz): eski havuzdaki hazır sandbox'lar yeni sınırla açılmaz.
    Ağlı (`-net`): çıkışı yalnızca vekile, belirteç claim'in ortamında (M1 adım 4, K5). Kalıcı alanlı (`-ws`):
    /workspace konuşmanın kalıcı diski (M1 adım 5). Tarayıcılı (`-br`, her zaman ağlı): sandboxd'nin yanında Playwright
    MCP (TA)."""
    parts = [limits.cpu_millis, limits.memory_mb, limits.disk_mb, images.sandbox, images.sandboxd,
             images.runtime_class, workspace_mb] + ([images.browser] if browser else [])
    key = json.dumps(parts)
    return ("py-" + hashlib.sha256(key.encode()).hexdigest()[:10] + ("-net" if network else "")
            + ("-ws" if workspace_mb else "") + ("-br" if browser else ""))


def quota(tenant_id: str, limits: Limits, concurrency: int, pool: int, workspaces: int = 0) -> dict:
    """Kurumun aynı anda en çok açık sandbox'ı: eşzamanlılık + hazır havuz (kopyalar arasında kesin sınır); askıdaki
    kalıcı alanlar pod saymaz, disk sayısı ayrı (`sandbox_workspaces_per_tenant`)."""
    pods = concurrency + pool
    return {"apiVersion": "v1", "kind": "ResourceQuota",
            "metadata": {"name": "sandbox", "namespace": namespace_of(tenant_id)},
            "spec": {"hard": {"pods": str(pods), "limits.cpu": f"{pods * limits.cpu_millis}m",
                              "limits.memory": f"{pods * limits.memory_mb}Mi",
                              "persistentvolumeclaims": str(workspaces)}}}


def template(tenant_id: str, limits: Limits, images: Images, network: bool = False,  # noqa: FBT001, FBT002 DZ2 taban (ADR-094)
             workspace_mb: int | None = None, browser: bool = False) -> dict:  # noqa: FBT001, FBT002 DZ2 taban (ADR-094)
    """`browser`: ağlı şablonun tarayıcılı eşi (TA) — sandboxd'nin payı küçük, kalan CPU ve bellek tarayıcı
    konteynerinin; ağ politikası tarayıcı portunu da yalnızca sandbox-service'e açar."""
    if browser and not (network and images.browser):
        raise ValueError("tarayıcılı şablon ağlı olmalı ve tarayıcı imajı tanımlı olmalı")
    if browser and not browser_fits(limits):
        raise ValueError("tarayıcı için sandbox sınırı küçük")
    workspace = max(1, limits.disk_mb - min(64, limits.disk_mb // 4))       # spec.py ile aynı bölüşüm
    tmp = max(1, limits.disk_mb - workspace)
    pod: dict = {
        "automountServiceAccountToken": False, "enableServiceLinks": False, "shareProcessNamespace": True,
        "priorityClassName": WORKLOAD_PRIORITY,                  # bellek baskısında önce çıkarılan (M1 adım 4)
        "securityContext": {"runAsUser": _UID, "runAsGroup": _UID, "runAsNonRoot": True, "fsGroup": _UID,
                            "seccompProfile": {"type": "RuntimeDefault"}},
        "initContainers": [{
            "name": "sandboxd", "image": images.sandboxd, "imagePullPolicy": images.pull_policy,
            "command": ["cp", "/usr/local/bin/sandboxd", f"{BIN}/sandboxd"], "securityContext": _SECURE,
            # Kota sınır isteyen her konteyneri (initContainer dahil) sınır taşımaya zorlar
            "resources": {"limits": {"cpu": "100m", "memory": "32Mi"}, "requests": {"cpu": "10m", "memory": "16Mi"}},
            "volumeMounts": [{"name": "bin", "mountPath": BIN}]}],
        "containers": [{
            "name": "sandbox", "image": images.sandbox, "imagePullPolicy": images.pull_policy,
            "command": [f"{BIN}/sandboxd", "--root-dir", WORKSPACE], "workingDir": WORKSPACE,
            "env": [{"name": "HOME", "value": "/tmp"}, {"name": "MPLCONFIGDIR", "value": "/tmp/mpl"},
                    {"name": "PYTHONDONTWRITEBYTECODE", "value": "1"}],
            "securityContext": _SECURE,
            "resources": {"limits": {"cpu": f"{limits.cpu_millis}m", "memory": f"{limits.memory_mb}Mi"},
                          "requests": {"cpu": "50m", "memory": "64Mi"}},
            "volumeMounts": [{"name": "workspace", "mountPath": WORKSPACE}, {"name": "tmp", "mountPath": "/tmp"},
                             {"name": "bin", "mountPath": BIN, "readOnly": True}]}],
        "volumes": [{"name": "tmp", "emptyDir": {"medium": "Memory", "sizeLimit": f"{tmp}Mi"}},
                    {"name": "bin", "emptyDir": {"sizeLimit": "64Mi"}}],
    }
    if browser:
        _add_browser(pod, limits, images)
    if not workspace_mb:                     # kalıcı alanlıda /workspace, şablonun disk talebinden (aşağıda)
        pod["volumes"].insert(0, {"name": "workspace",
                                  "emptyDir": {"medium": "Memory", "sizeLimit": f"{workspace}Mi"}})
    if images.runtime_class:
        pod["runtimeClassName"] = images.runtime_class
    # Ağsız: çıkış yok. Ağlı: yalnızca vekile (DNS bile yok; ad vekilde çözülür, ADR-053)
    egress = [{"to": [{"namespaceSelector": {"matchLabels": EGRESS_ROLE}, "podSelector": {"matchLabels": EGRESS_POD}}],
               "ports": [{"port": EGRESS_PORT, "protocol": "TCP"}]}] if network else []
    spec: dict = {
        "networkPolicyManagement": "Managed",
        "networkPolicy": {
            "ingress": [{"from": [{"namespaceSelector": {"matchLabels": SERVICE_ROLE},
                                   "podSelector": {"matchLabels": SERVICE_POD}}],
                         "ports": [{"port": p, "protocol": "TCP"}
                                   for p in (*SANDBOXD_PORTS, *((BROWSER_PORT,) if browser else ()))]}],
            "egress": egress},
        "podTemplate": {"spec": pod}}
    if network:
        spec["envVarsInjectionPolicy"] = "Allowed"     # yalnızca ağlı şablonda: vekil belirteci claim'den
    if workspace_mb:
        # Konuşmanın kalıcı diski (agent-sandbox volumeClaimTemplates): askıya alınınca kalır, sürdürülünce aynı disk.
        # Boyut k3s local-path'te uygulanmaz; çalıştırma sonunda ölçülür (M1 adım 5, TL)
        spec["volumeClaimTemplates"] = [{"metadata": {"name": "workspace"},
                                         "spec": {"accessModes": ["ReadWriteOnce"],
                                                  "resources": {"requests": {"storage": f"{workspace_mb}Mi"}}}}]
    return {"apiVersion": EXT, "kind": "SandboxTemplate",
            "metadata": {"name": template_name(limits, images, network, workspace_mb, browser),
                         "namespace": namespace_of(tenant_id)},
            "spec": spec}


def browser_fits(limits: Limits) -> bool:
    return limits.cpu_millis >= BROWSER_MIN[0] and limits.memory_mb >= BROWSER_MIN[1]


def _add_browser(pod: dict, limits: Limits, images: Images) -> None:
    """Playwright MCP konteyneri: aynı güvenlik bağlamı (kök değil, salt okunur kök, yetkisiz); yazılabilir yalnızca
    kendi /tmp'si ve /dev/shm (Chromium), ikisi de bellekte ve konteynerin bellek sınırına sayılır."""
    cpu_box, mem_box = BROWSER_SANDBOXD
    pod["containers"][-1]["resources"]["limits"] = {"cpu": f"{cpu_box}m", "memory": f"{mem_box}Mi"}
    memory = limits.memory_mb - mem_box               # pod toplamı kurumun sandbox sınırı (kota pod başına sayar)
    # İlk konteyner: claim'in ortamı (vekil belirteci) konteyner adı verilmeden ilk konteynere yazılır (agent-sandbox)
    pod["containers"].insert(0, {
        "name": "browser", "image": images.browser, "imagePullPolicy": images.pull_policy,
        "env": [{"name": "HOME", "value": "/tmp"}], "securityContext": _SECURE,
        "ports": [{"containerPort": BROWSER_PORT, "protocol": "TCP"}],
        # TH: Playwright MCP dinleyene kadar pod hazır sayılmaz (claim hazırlığı pod'dan; gVisor'da açılış yavaş)
        "readinessProbe": {"tcpSocket": {"port": BROWSER_PORT}, "periodSeconds": 1},
        "resources": {"limits": {"cpu": f"{limits.cpu_millis - cpu_box}m", "memory": f"{memory}Mi"},
                      "requests": {"cpu": "100m", "memory": "256Mi"}},
        "volumeMounts": [{"name": "browser-tmp", "mountPath": "/tmp"}, {"name": "shm", "mountPath": "/dev/shm"}]})
    pod["volumes"] += [{"name": "browser-tmp", "emptyDir": {"medium": "Memory", "sizeLimit": f"{memory // 4}Mi"}},
                       {"name": "shm", "emptyDir": {"medium": "Memory", "sizeLimit": "256Mi"}}]


def variants(network_enabled: bool, workspace_mb: int | None) -> list[tuple[bool, int | None]]:  # noqa: FBT001 DZ2 taban (ADR-094)
    """Kurumun alanındaki şablonlar: ağsız; vekil varsa ağlı; kalıcı alan isteniyorsa ikisinin kalıcı eşi."""
    nets = (False, True) if network_enabled else (False,)
    return [(n, w) for n in nets for w in ((None, workspace_mb) if workspace_mb else (None,))]


def warm_pool(tenant_id: str, limits: Limits, images: Images, replicas: int, network: bool = False,  # noqa: FBT001, FBT002 DZ2 taban (ADR-094)
              workspace_mb: int | None = None, browser: bool = False) -> dict:  # noqa: FBT001, FBT002 DZ2 taban (ADR-094)
    """Yalnızca ağsız geçici şablonun havuzu dolu; ağlı (claim ortamı, K5) ve kalıcı alanlı (konuşmaya bağlı) boş."""
    name = template_name(limits, images, network, workspace_mb, browser)
    return {"apiVersion": EXT, "kind": "SandboxWarmPool",
            "metadata": {"name": name, "namespace": namespace_of(tenant_id)},
            "spec": {"replicas": replicas, "sandboxTemplateRef": {"name": name}}}
