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
from collections.abc import AsyncGenerator, Coroutine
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
from modules.sandbox.domain.spec import BROWSER_PREFIX, TRANSIENT_PREFIX, UNAVAILABLE, Room, SpaceFullError

log = logging.getLogger("hisar.sandbox")
GROUP, VERSION = "extensions.agents.x-k8s.io", "v1beta1"
CORE_GROUP = "agents.x-k8s.io"
OPEN_S = 55                                      # hazır olma beklemesi; çağıranın açılış payından (60 sn) kısa (CAK)
SETTLE_S = 3.0                                   # sınır aşılmışken fazla claim'lerin geri verilmesi için beklenen
SETTLE_POLL_S = 0.1
FILE_IO_TIMEOUT_S = 120                          # sandbox'a dosya yazma / okuma (büyük çıktı dosyası)
_MERGE = "application/merge-patch+json"          # istemci aksi hâlde JSON-Patch seçer (gövde liste ister)
_PLURALS = {"SandboxTemplate": "sandboxtemplates", "SandboxWarmPool": "sandboxwarmpools"}
_GONE = ("sandbox_session_not_found", 404, "Sandbox oturumu yok ya da süresi doldu")


class _CoreApi(Protocol):
    """Kullanılan `CoreV1Api` uçları (eşzamansız çağrı; gövde sözlük olarak döner)."""

    async def create_namespace(self, body: dict) -> Any: ...
    async def create_namespaced_resource_quota(self, namespace: str, body: dict) -> Any: ...
    async def patch_namespaced_resource_quota(self, name: str, namespace: str, body: dict, *,
                                              _content_type: str) -> Any: ...


class _CustomApi(Protocol):
    """Kullanılan `CustomObjectsApi` uçları: özel kaynak gövdesi sözlüktür."""

    async def list_cluster_custom_object(self, group: str, version: str, plural: str) -> dict: ...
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


async def _together(*work: Coroutine[Any, Any, Any]) -> None:
    """İşler birlikte koşar; biri düşerse öteki iptal edilir ve onun hatası (grupsuz) yükselir."""
    try:
        async with asyncio.TaskGroup() as group:
            for each in work:
                group.create_task(each)
    except BaseExceptionGroup as failed:
        raise failed.exceptions[0] from None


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
            raise AppError(*UNAVAILABLE) from None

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

    async def active(self, namespace: str) -> tuple[int, int]:
        spaces = [ns for _, _, ns in await self._open_claims()]
        return spaces.count(namespace), len(spaces)

    async def _open_claims(self) -> list[tuple[str, str, str]]:
        """Bütün kurumların açık claim'leri: (oluşturma anı, ad, alan), bütün kopyalarda aynı sırayla. Silinmekte olan
        claim sayılmaz; servisin açmadığı ad da (eski sürümün diskli alanı) sayılmaz."""
        try:
            claims = await self._custom.list_cluster_custom_object(GROUP, VERSION, "sandboxclaims")
        except ApiException:
            raise AppError(*UNAVAILABLE) from None
        return sorted((c["metadata"].get("creationTimestamp", ""), c["metadata"]["name"], c["metadata"]["namespace"])
                      for c in claims.get("items", [])
                      if c["metadata"]["name"].startswith((TRANSIENT_PREFIX, BROWSER_PREFIX))
                      and not c["metadata"].get("deletionTimestamp"))

    # --- oturum ------------------------------------------------------------------------------------------------
    async def claim(self, namespace: str, pool: str, name: str, ttl_s: int, labels: dict[str, str],
                    room: Room, env: dict[str, str] | None = None) -> None:
        started = time.monotonic()
        try:
            async with asyncio.timeout(self._ready):
                await _together(self._sdk.create_sandbox(pool, namespace, sandbox_ready_timeout=self._ready,
                                                         labels=labels, claim_name=name, shutdown_after_seconds=ttl_s,
                                                         env=env), self._settle(namespace, name, room))
        except SpaceFullError:
            await asyncio.shield(self._abandon(namespace, name))
            raise
        except BaseException as exc:              # iptal ve beklenmeyen hata dahil: claim sahipsiz kalmaz (CAK)
            log.error("sandbox.open_failed", extra={"reason": _open_reason(exc),
                                                    "open_ms": round((time.monotonic() - started) * 1000)})
            await asyncio.shield(self._abandon(namespace, name))
            if isinstance(exc, (SandboxError, ApiException, TimeoutError)):
                raise AppError(*UNAVAILABLE) from None
            raise

    async def _settle(self, namespace: str, name: str, room: Room) -> None:
        """Claim oluştuktan sonra yeniden sayım: sayıp açmak arasında başka çağrı ya da kopya da açmış olabilir.

        Yer ancak kendisi dahil açık claim'ler sınırın içindeyken alınır; yerini almış olan sonraki sayımlarda hep
        görüldüğü için sınır aşılmaz. Aşılmışsa sırada (oluşturma anı, ad) sınırın dışında kalan hemen geri verir,
        içinde kalan onları bekler: hepsi birden vazgeçmez. Aynı saniyede sıra addan geldiği için yerini almış birinin
        önünde görünen claim beklerse boşalan olmaz; süresi dolunca o da geri verir."""
        waiting_since: float | None = None
        while True:
            claims = await self._open_claims()
            place = next((i for i, (_, n, ns) in enumerate(claims) if (n, ns) == (name, namespace)), None)
            if place is not None:
                spaces = [ns for _, _, ns in claims]
                if beyond := room.full(spaces[:place].count(namespace), place):
                    raise SpaceFullError(beyond)
                over = room.full(spaces.count(namespace) - 1, len(spaces) - 1)      # kendisi dışındakiler
                if over is None:
                    return
                waiting_since = waiting_since or time.monotonic()
                if time.monotonic() - waiting_since >= SETTLE_S:
                    raise SpaceFullError(over)
            await asyncio.sleep(SETTLE_POLL_S)

    async def _abandon(self, namespace: str, name: str) -> None:
        with contextlib.suppress(AppError):       # silinemezse ömrü dolunca denetleyici siler; hata loglandı
            await self.release(namespace, name)

    async def _handle(self, namespace: str, name: str):
        try:
            return await self._sdk.get_sandbox(name, namespace)
        except (SandboxNotFoundError, SandboxNotReadyError, SandboxClaimFailedError):
            raise AppError(*_GONE) from None
        except (SandboxError, ApiException):
            raise AppError(*UNAVAILABLE) from None

    async def run(self, namespace: str, name: str, command: str, timeout_s: int) -> tuple[int, str, str, bool]:
        handle = await self._handle(namespace, name)
        try:
            r = await handle.commands.run(command, timeout=timeout_s + 30, command_timeout=timeout_s)
        except SandboxError:
            raise AppError(*UNAVAILABLE) from None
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
            raise AppError(*UNAVAILABLE) from None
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
            raise AppError(*UNAVAILABLE) from None

    async def renew(self, namespace: str, name: str, ttl_s: int) -> None:
        try:
            await self._renew(namespace, name, ttl_s)
        except ApiException as exc:
            if exc.status == HTTPStatus.NOT_FOUND:
                raise AppError(*_GONE) from None
            raise AppError(*UNAVAILABLE) from None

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
            raise AppError(*UNAVAILABLE)
        return ip

    async def release(self, namespace: str, name: str) -> None:
        try:
            await self._custom.delete_namespaced_custom_object(GROUP, VERSION, namespace, "sandboxclaims", name)
        except ApiException as exc:
            if exc.status != HTTPStatus.NOT_FOUND:
                log.error("sandbox.release_failed", extra={"status": exc.status})
                raise AppError(*UNAVAILABLE) from None
        await self._sdk.delete_sandbox(name, namespace)      # açık bağlantıyı kapatır; silme hatasını yutar

    async def _claim_and_box(self, namespace: str, name: str) -> tuple[dict, dict | None] | None:
        try:
            claim = await self._custom.get_namespaced_custom_object(GROUP, VERSION, namespace, "sandboxclaims", name)
        except ApiException as exc:
            if exc.status == HTTPStatus.NOT_FOUND:
                return None
            raise AppError(*UNAVAILABLE) from None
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
        return "Running" if box else "Pending", dict(claim["metadata"].get("labels") or {})

    async def _renew(self, namespace: str, name: str, ttl_s: int) -> None:
        until = (datetime.now(UTC) + timedelta(seconds=ttl_s)).strftime("%Y-%m-%dT%H:%M:%SZ")
        await self._custom.patch_namespaced_custom_object(
            GROUP, VERSION, namespace, "sandboxclaims", name,
            {"spec": {"lifecycle": {"shutdownTime": until, "shutdownPolicy": "Delete"}}}, _content_type=_MERGE)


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
