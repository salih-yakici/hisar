"""`SandboxCluster` uygulaması (M1 adım 3): kurum alanı `kubernetes_asyncio` ile, claim / komut / dosya agent-sandbox
SDK'sıyla (`k8s-agent-sandbox`, `sandboxd` kipi, küme içi pod IP'si). İçerik loglanmaz (ANAYASA §7.7).

Yetki: sandbox-service'in servis hesabı (infra/sandbox/k8s/hisar-base.yaml): yalnızca kurum namespace'lerinde
(ValidatingAdmissionPolicy) namespace, kota, şablon, havuz, claim; pod okur, oluşturamaz.
"""
from __future__ import annotations

import asyncio
import contextlib
import logging
import time
from collections.abc import AsyncGenerator
from datetime import UTC, datetime, timedelta
from http import HTTPStatus
from typing import Any, Protocol, cast

from k8s_agent_sandbox.async_sandbox_client import AsyncSandboxClient
from k8s_agent_sandbox.exceptions import (
    SandboxClaimFailedError,
    SandboxError,
    SandboxNotFoundError,
    SandboxNotReadyError,
    SandboxRequestError,
)
from k8s_agent_sandbox.models import SandboxdInClusterConnectionConfig
from kubernetes_asyncio import client as k8s
from kubernetes_asyncio import config as k8s_config
from kubernetes_asyncio.client.exceptions import ApiException

from hisar_core.errors import AppError

log = logging.getLogger("hisar.sandbox")
GROUP, VERSION = "extensions.agents.x-k8s.io", "v1beta1"
CORE_GROUP = "agents.x-k8s.io"
OPEN_S = 55                                      # hazır olma beklemesi; çağıranın açılış payından (60 sn) kısa (CAK)
FILE_IO_TIMEOUT_S = 120                          # sandbox'a dosya yazma / okuma (büyük çıktı dosyası)
_MERGE = "application/merge-patch+json"          # istemci aksi hâlde JSON-Patch seçer (gövde liste ister)
_PLURALS = {"SandboxTemplate": "sandboxtemplates", "SandboxWarmPool": "sandboxwarmpools"}
_UNAVAILABLE = ("sandbox_unavailable", 502, "Kod çalıştırma ortamına ulaşılamadı")
_GONE = ("sandbox_session_not_found", 404, "Sandbox oturumu yok ya da süresi doldu")


class _CoreApi(Protocol):
    """Kullanılan `CoreV1Api` uçları (eşzamansız çağrı; gövde sözlük olarak döner)."""

    async def create_namespace(self, body: dict) -> Any: ...
    async def create_namespaced_resource_quota(self, namespace: str, body: dict) -> Any: ...
    async def patch_namespaced_resource_quota(self, name: str, namespace: str, body: dict, *,
                                              _content_type: str) -> Any: ...


class _CustomApi(Protocol):
    """Kullanılan `CustomObjectsApi` uçları: özel kaynak gövdesi sözlüktür."""

    async def list_namespaced_custom_object(self, group: str, version: str, namespace: str,
                                            plural: str) -> dict: ...
    async def get_namespaced_custom_object(self, group: str, version: str, namespace: str, plural: str,
                                           name: str) -> dict: ...
    async def create_namespaced_custom_object(self, group: str, version: str, namespace: str, plural: str,
                                              body: dict) -> dict: ...
    async def patch_namespaced_custom_object(self, group: str, version: str, namespace: str, plural: str,
                                             name: str, body: dict, *, _content_type: str) -> dict: ...
    async def delete_namespaced_custom_object(self, group: str, version: str, namespace: str, plural: str,
                                              name: str) -> dict: ...


def _open_reason(exc: BaseException) -> str:
    """Açılış hatasının günlükteki kodu (kapalı küme; hata metni yazılmaz)."""
    match exc:
        case asyncio.CancelledError():
            return "cancelled"
        case SandboxNotReadyError() | TimeoutError():
            return "not_ready"
        case SandboxClaimFailedError():
            return "claim_failed"
        case ApiException():
            return "api_error"
        case _:
            return "error"


class _Buffer:
    """SDK'nın akış hedefi (`AsyncBinaryWriter`)."""

    def __init__(self) -> None:
        self.content = bytearray()

    async def write(self, data: bytes, /) -> int:
        self.content += data
        return len(data)


class K8sSandboxCluster:
    def __init__(self, api: k8s.ApiClient, sandboxes: AsyncSandboxClient, ready_timeout_s: int = OPEN_S, *,
                 core: _CoreApi | None = None, custom: _CustomApi | None = None) -> None:
        """`core` / `custom`: yalnızca testlerde (sahte Kubernetes API)."""
        # kubernetes_asyncio'nun üretilmiş istemcisi her ucu `async_req` birleşimiyle (ApplyResult | yanıt türleri)
        # tipler; kullanılan uçlar eşzamansız ve sözlük döner (dış kütüphane tip sınırı)
        self._core = core or cast(_CoreApi, k8s.CoreV1Api(api))
        self._custom = custom or cast(_CustomApi, k8s.CustomObjectsApi(api))
        self._sdk, self._ready = sandboxes, ready_timeout_s

    # --- kurum alanı -------------------------------------------------------------------------------------------
    async def ensure(self, namespace: str, objects: list[dict], keep: set[str]) -> None:
        try:
            for obj in objects:
                await self._apply(namespace, obj)
            for kind in ("SandboxWarmPool", "SandboxTemplate"):      # önce havuz: şablonu kullanan kalmasın
                listed = await self._custom.list_namespaced_custom_object(GROUP, VERSION, namespace, _PLURALS[kind])
                for item in listed.get("items", []):
                    if item["metadata"]["name"] not in keep:
                        await self._custom.delete_namespaced_custom_object(
                            GROUP, VERSION, namespace, _PLURALS[kind], item["metadata"]["name"])
        except ApiException as exc:
            log.error("sandbox.cluster_ensure_failed", extra={"status": exc.status, "reason": exc.reason})
            raise AppError(*_UNAVAILABLE) from None

    async def _apply(self, namespace: str, obj: dict) -> None:
        kind, name = obj["kind"], obj["metadata"]["name"]
        try:
            if kind == "Namespace":
                await self._core.create_namespace(obj)
            elif kind == "ResourceQuota":
                await self._core.create_namespaced_resource_quota(namespace, obj)
            else:
                await self._custom.create_namespaced_custom_object(GROUP, VERSION, namespace, _PLURALS[kind], obj)
        except ApiException as exc:
            if exc.status != HTTPStatus.CONFLICT:
                raise
            if kind == "ResourceQuota":                                   # sınır değişmiş olabilir
                await self._core.patch_namespaced_resource_quota(name, namespace, {"spec": obj["spec"]},
                                                                 _content_type=_MERGE)
            elif kind == "SandboxWarmPool":
                await self._custom.patch_namespaced_custom_object(
                    GROUP, VERSION, namespace, _PLURALS[kind], name, {"spec": obj["spec"]}, _content_type=_MERGE)

    async def active(self, namespace: str) -> int:
        """Çalışan oturum sayısı: silinmekte olan claim ve askıdaki kalıcı alan sayılmaz."""
        try:
            claims = await self._custom.list_namespaced_custom_object(GROUP, VERSION, namespace, "sandboxclaims")
            boxes = await self._custom.list_namespaced_custom_object(CORE_GROUP, VERSION, namespace, "sandboxes")
        except ApiException as exc:
            # alan henüz yok
            if exc.status == HTTPStatus.NOT_FOUND:
                return 0
            raise AppError(*_UNAVAILABLE) from None
        suspended = {b["metadata"]["name"] for b in boxes.get("items", [])
                     if b.get("spec", {}).get("operatingMode") == "Suspended"}
        return sum(1 for c in claims.get("items", []) if not c["metadata"].get("deletionTimestamp")
                   and (c.get("status") or {}).get("sandbox", {}).get("name") not in suspended)

    # --- oturum ------------------------------------------------------------------------------------------------
    async def claim(self, namespace: str, pool: str, name: str, ttl_s: int, labels: dict[str, str],
                    env: dict[str, str] | None = None) -> None:
        started = time.monotonic()
        try:
            async with asyncio.timeout(self._ready):
                await self._sdk.create_sandbox(pool, namespace, sandbox_ready_timeout=self._ready, labels=labels,
                                               claim_name=name, shutdown_after_seconds=ttl_s, env=env)
        except BaseException as exc:              # iptal ve beklenmeyen hata dahil: claim sahipsiz kalmaz (CAK)
            log.error("sandbox.open_failed", extra={"reason": _open_reason(exc),
                                                    "open_ms": round((time.monotonic() - started) * 1000)})
            await asyncio.shield(self._abandon(namespace, name))
            if isinstance(exc, (SandboxError, ApiException, TimeoutError)):
                raise AppError(*_UNAVAILABLE) from None
            raise

    async def _abandon(self, namespace: str, name: str) -> None:
        with contextlib.suppress(AppError):       # silinemezse ömrü dolunca denetleyici siler; hata loglandı
            await self.release(namespace, name)

    async def _handle(self, namespace: str, name: str):
        try:
            return await self._sdk.get_sandbox(name, namespace)
        except (SandboxNotFoundError, SandboxNotReadyError, SandboxClaimFailedError):
            raise AppError(*_GONE) from None
        except (SandboxError, ApiException):
            raise AppError(*_UNAVAILABLE) from None

    async def run(self, namespace: str, name: str, command: str, timeout_s: int) -> tuple[int, str, str, bool]:
        handle = await self._handle(namespace, name)
        try:
            r = await handle.commands.run(command, timeout=timeout_s + 30, command_timeout=timeout_s)
        except SandboxError:
            raise AppError(*_UNAVAILABLE) from None
        return r.exit_code, r.stdout, r.stderr, r.timed_out

    async def write(self, namespace: str, name: str, path: str, data: bytes) -> None:
        handle = await self._handle(namespace, name)
        try:
            await handle.files.write(path, data, timeout=FILE_IO_TIMEOUT_S)
        except SandboxError:
            raise AppError("sandbox_write_failed", 422, "Dosya yazılamadı (alan dolu olabilir)") from None

    async def read(self, namespace: str, name: str, path: str, max_bytes: int) -> bytes | None:
        handle, data = await self._handle(namespace, name), _Buffer()
        try:
            await handle.files.read_to(path, data, timeout=FILE_IO_TIMEOUT_S, max_bytes=max_bytes)
        except SandboxError as exc:
            if isinstance(exc, SandboxRequestError) and exc.status_code == HTTPStatus.NOT_FOUND:
                return None
            raise AppError(*_UNAVAILABLE) from None
        except RuntimeError:                                               # SDK: sınır aşıldı
            raise AppError("sandbox_file_too_large", 413, "Dosya sınırı aşıldı") from None
        return bytes(data.content)

    async def annotations(self, namespace: str, name: str) -> dict[str, str]:
        found = await self._claim_and_box(namespace, name)
        return dict(found[0]["metadata"].get("annotations") or {}) if found else {}

    async def annotate(self, namespace: str, name: str, values: dict[str, str]) -> None:
        try:
            await self._custom.patch_namespaced_custom_object(GROUP, VERSION, namespace, "sandboxclaims", name,
                                                              {"metadata": {"annotations": values}},
                                                              _content_type=_MERGE)
        except ApiException:
            raise AppError(*_UNAVAILABLE) from None

    async def renew(self, namespace: str, name: str, ttl_s: int) -> None:
        try:
            await self._renew(namespace, name, ttl_s)
        except ApiException as exc:
            if exc.status == HTTPStatus.NOT_FOUND:
                raise AppError(*_GONE) from None
            raise AppError(*_UNAVAILABLE) from None

    async def age_s(self, namespace: str, name: str) -> float | None:
        found = await self._claim_and_box(namespace, name)
        if found is None or found[0]["metadata"].get("deletionTimestamp"):
            return None
        now, until = datetime.now(UTC), found[0].get("spec", {}).get("lifecycle", {}).get("shutdownTime")
        if until and datetime.fromisoformat(until) <= now:
            return None
        return (now - datetime.fromisoformat(found[0]["metadata"]["creationTimestamp"])).total_seconds()

    async def pod_ip(self, namespace: str, name: str) -> str:
        handle = await self._handle(namespace, name)
        ip = await handle.get_pod_ip()
        if not ip:
            raise AppError(*_UNAVAILABLE)
        return ip

    async def release(self, namespace: str, name: str) -> None:
        try:
            await self._custom.delete_namespaced_custom_object(GROUP, VERSION, namespace, "sandboxclaims", name)
        except ApiException as exc:
            if exc.status != HTTPStatus.NOT_FOUND:
                log.error("sandbox.release_failed", extra={"status": exc.status})
                raise AppError(*_UNAVAILABLE) from None
        await self._sdk.delete_sandbox(name, namespace)      # açık bağlantıyı kapatır; silme hatasını yutar

    # --- kalıcı alan (M1 adım 5) ---------------------------------------------------------------------------
    async def _claim_and_box(self, namespace: str, name: str) -> tuple[dict, dict | None] | None:
        try:
            claim = await self._custom.get_namespaced_custom_object(GROUP, VERSION, namespace, "sandboxclaims", name)
        except ApiException as exc:
            if exc.status == HTTPStatus.NOT_FOUND:
                return None
            raise AppError(*_UNAVAILABLE) from None
        box_name = (claim.get("status") or {}).get("sandbox", {}).get("name")
        if not box_name:
            return claim, None
        try:
            box = await self._custom.get_namespaced_custom_object(CORE_GROUP, VERSION, namespace, "sandboxes",
                                                                  box_name)
        except ApiException:
            box = None
        return claim, box

    async def state(self, namespace: str, name: str) -> tuple[str, dict[str, str]] | None:
        found = await self._claim_and_box(namespace, name)
        if found is None or found[0]["metadata"].get("deletionTimestamp"):
            return None
        claim, box = found
        mode = (box or {}).get("spec", {}).get("operatingMode", "Running") if box else "Pending"
        return mode, dict(claim["metadata"].get("labels") or {})

    async def _renew(self, namespace: str, name: str, ttl_s: int) -> None:
        until = (datetime.now(UTC) + timedelta(seconds=ttl_s)).strftime("%Y-%m-%dT%H:%M:%SZ")
        await self._custom.patch_namespaced_custom_object(
            GROUP, VERSION, namespace, "sandboxclaims", name,
            {"spec": {"lifecycle": {"shutdownTime": until, "shutdownPolicy": "Delete"}}}, _content_type=_MERGE)

    async def _mode(self, namespace: str, box: dict, mode: str, env: dict[str, str] | None = None) -> None:
        patch: dict = {"spec": {"operatingMode": mode}}
        if env:                       # ağlı alan: sürdürmede yeni vekil belirteci (izin listesi her çalıştırmada)
            containers = box["spec"]["podTemplate"]["spec"]["containers"]
            for c in containers:
                c["env"] = [e for e in c.get("env", []) if e["name"] not in env] + [
                    {"name": k, "value": v} for k, v in env.items()]
            patch["spec"]["podTemplate"] = {"spec": {"containers": containers}}
        await self._custom.patch_namespaced_custom_object(CORE_GROUP, VERSION, namespace, "sandboxes",
                                                          box["metadata"]["name"], patch, _content_type=_MERGE)

    async def suspend(self, namespace: str, name: str, ttl_s: int) -> None:
        try:
            found = await self._claim_and_box(namespace, name)
            if found is None or found[1] is None:
                return
            with contextlib.suppress(SandboxError):          # bu sürecin bağlantısı kapanır (SDK'nın açık API'si)
                await (await self._sdk.get_sandbox(name, namespace)).close_connection()
            await self._mode(namespace, found[1], "Suspended")
            await self._renew(namespace, name, ttl_s)
        except ApiException:
            log.warning("sandbox.suspend_failed", exc_info=True)

    async def resume(self, namespace: str, name: str, ttl_s: int, env: dict[str, str] | None) -> None:
        found = await self._claim_and_box(namespace, name)
        if found is None or found[1] is None:
            raise AppError(*_GONE)
        try:
            await self._renew(namespace, name, ttl_s)
            await self._mode(namespace, found[1], "Running", env)
            await self._sdk.get_sandbox(name, namespace, resolve_timeout=self._ready)
            for _ in range(self._ready * 2):                               # yeni pod hazır olana kadar
                box = await self._custom.get_namespaced_custom_object(CORE_GROUP, VERSION, namespace, "sandboxes",
                                                                      found[1]["metadata"]["name"])
                if any(c.get("type") == "Ready" and c.get("status") == "True"
                       for c in (box.get("status") or {}).get("conditions", [])):
                    return
                await asyncio.sleep(0.5)
        except (ApiException, SandboxError):
            log.error("sandbox.resume_failed", exc_info=True)
            raise AppError(*_UNAVAILABLE) from None
        raise AppError("sandbox_busy", 429, "Çalışma alanı açılamadı; biraz sonra tekrar dene")


@contextlib.asynccontextmanager
async def in_cluster() -> AsyncGenerator[K8sSandboxCluster]:
    """Küme içinde servis hesabıyla kurulan küme bağdaştırıcısı (sandbox-service açılışı). `sandboxd`'ye sandbox'ın
    pod IP'sinden (şablonun ağ politikası yalnızca bu sürecin pod'unu kabul eder). Claim'leri servis yönetir: SDK'nın
    çıkışta silmesi kapalı. Çıkışta SDK istemcisi ve Kubernetes API istemcisi kapanır."""
    k8s_config.load_incluster_config()
    async with k8s.ApiClient() as api:
        sandboxes = AsyncSandboxClient(SandboxdInClusterConnectionConfig(mode="in-cluster-pod-ip"), cleanup=False,
                                       api_client=api)
        try:
            yield K8sSandboxCluster(api, sandboxes)
        finally:
            await sandboxes.close()
