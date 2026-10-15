"""`SandboxCluster` uygulaması (M1 adım 3): kurum alanı `kubernetes_asyncio` ile, claim / komut / dosya agent-sandbox
SDK'sıyla (`k8s-agent-sandbox`, `sandboxd` kipi, küme içi pod IP'si). İçerik loglanmaz (ANAYASA §7.7).

Yetki: sandbox-service'in servis hesabı (infra/sandbox/k8s/hisar-base.yaml): yalnızca kurum namespace'lerinde
(ValidatingAdmissionPolicy) namespace, kota, şablon, havuz, claim; pod okur, oluşturamaz.
"""
from __future__ import annotations

import logging

from k8s_agent_sandbox import AsyncSandboxClient
from k8s_agent_sandbox.exceptions import (
    SandboxClaimFailedError,
    SandboxError,
    SandboxNotFoundError,
    SandboxNotReadyError,
    SandboxRequestError,
)
from kubernetes_asyncio import client as k8s
from kubernetes_asyncio.client.exceptions import ApiException

from hisar_core.errors import AppError

log = logging.getLogger("hisar.sandbox")
GROUP, VERSION = "extensions.agents.x-k8s.io", "v1beta1"
_MERGE = "application/merge-patch+json"          # istemci aksi hâlde JSON-Patch seçer (gövde liste ister)
_PLURALS = {"SandboxTemplate": "sandboxtemplates", "SandboxWarmPool": "sandboxwarmpools"}
_UNAVAILABLE = ("sandbox_unavailable", 503, "Kod çalıştırma ortamına ulaşılamadı")
_GONE = ("sandbox_session_not_found", 404, "Sandbox oturumu yok ya da süresi doldu")


class K8sSandboxCluster:
    def __init__(self, api: k8s.ApiClient, sandboxes: AsyncSandboxClient, ready_timeout_s: int = 60, *,
                 core=None, custom=None) -> None:
        """`core` / `custom`: yalnızca testlerde (sahte Kubernetes API)."""
        self._core, self._custom = core or k8s.CoreV1Api(api), custom or k8s.CustomObjectsApi(api)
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
            if exc.status != 409:
                raise
            if kind == "ResourceQuota":                                   # sınır değişmiş olabilir
                await self._core.patch_namespaced_resource_quota(name, namespace, {"spec": obj["spec"]},
                                                                 _content_type=_MERGE)
            elif kind == "SandboxWarmPool":
                await self._custom.patch_namespaced_custom_object(
                    GROUP, VERSION, namespace, _PLURALS[kind], name, {"spec": obj["spec"]}, _content_type=_MERGE)

    async def active(self, namespace: str) -> int:
        try:
            listed = await self._custom.list_namespaced_custom_object(GROUP, VERSION, namespace, "sandboxclaims")
        except ApiException as exc:
            if exc.status == 404:                                         # alan henüz yok
                return 0
            raise AppError(*_UNAVAILABLE) from None
        # silinmekte olan claim sayılmaz (kapatılan oturum sonlandırılırken yeni oturum açılabilsin)
        return sum(1 for c in listed.get("items", []) if not c["metadata"].get("deletionTimestamp"))

    # --- oturum ------------------------------------------------------------------------------------------------
    async def claim(self, namespace: str, pool: str, name: str, ttl_s: int, labels: dict[str, str],
                    env: dict[str, str] | None = None) -> None:
        try:
            await self._sdk.create_sandbox(pool, namespace, sandbox_ready_timeout=self._ready, labels=labels,
                                           claim_name=name, shutdown_after_seconds=ttl_s, env=env)
        except (SandboxNotReadyError, SandboxClaimFailedError, TimeoutError):
            await self.release(namespace, name)                          # kota dolu ya da düğüm meşgul
            raise AppError("sandbox_busy", 429, "Eşzamanlı sandbox sınırı dolu; biraz sonra tekrar dene") from None
        except (SandboxError, ApiException):
            log.error("sandbox.claim_failed", exc_info=True)
            raise AppError(*_UNAVAILABLE) from None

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
            await handle.files.write(path, data, timeout=120)
        except SandboxError:
            raise AppError("sandbox_write_failed", 422, "Dosya yazılamadı (alan dolu olabilir)") from None

    async def read(self, namespace: str, name: str, path: str) -> bytes | None:
        handle = await self._handle(namespace, name)
        try:
            return await handle.files.read(path, timeout=120)
        except SandboxRequestError as exc:
            if exc.status_code == 404:
                return None
            raise AppError(*_UNAVAILABLE) from None

    async def release(self, namespace: str, name: str) -> None:
        await self._sdk.delete_sandbox(name, namespace)                    # SDK hata yutar ve loglar
