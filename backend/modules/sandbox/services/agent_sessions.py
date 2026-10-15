"""Sandbox oturumları agent-sandbox ile (M1 adım 3; `SANDBOX_BACKEND=agent-sandbox`): Docker oturum servisiyle aynı
yüz (`SessionService`), yaşam döngüsü, komut ve dosya agent-sandbox'ta.

Oturum = kurumun namespace'inde hazır havuzdan bir claim; kimlik claim adı (tahmin edilemez). Durum Kubernetes'te:
her sandbox-service kopyası her oturumu çözer, kurum sayacı claim sayısı + kota (`ResourceQuota`). Kurumun alanı
(namespace, kota, şablon, havuz) ilk kullanımda ve sınır değişince kurulur. İçerik loglanmaz; yalnızca süre, çıkış
kodu, zaman aşımı.

Bugünkü Docker yolundan farklar: zaman aşımında o ana kadarki çıktı dönmez (`sandboxd`, çıkış 124); bellek taşması
`sandboxd`'yi de düşürebilir — Kubernetes yeniden başlatır, dosyalar kalır (M1 §7). Ağlı oturum adım 4'te: o güne
kadar oturum ağsızdır (`network=False`, Docker yolunda vekil yapılandırılmadığında olduğu gibi).
"""
from __future__ import annotations

import logging
import secrets
import shlex
import time
from dataclasses import dataclass
from uuid import UUID

from hisar_core.errors import AppError
from modules.sandbox.domain import k8s
from modules.sandbox.domain.spec import WORKSPACE, Limits, PathError, clip, workspace_path
from modules.sandbox.ports import SandboxCluster
from modules.sandbox.services.sessions import ExecResult

log = logging.getLogger("hisar.sandbox")
LIST_SCRIPT = ["find", "{path}", "-maxdepth", "4", "-type", "f", "-not", "-path", "*/.hisar/*", "-printf", "%s\t%P\n"]


@dataclass(frozen=True)
class Opened:
    id: str
    network: bool = False


class AgentSandboxSessions:
    def __init__(self, cluster: SandboxCluster, images: k8s.Images, caps: Limits, max_output: int, max_file: int,
                 pool: int = 1) -> None:
        self._cluster, self._images, self._caps, self._pool = cluster, images, caps, pool
        self._max_output, self._max_file = max_output, max_file
        self._ready: set[tuple[str, str, int]] = set()          # (namespace, şablon, eşzamanlılık): kuruldu

    @property
    def runtime(self) -> str:
        """Sağlık ve oturum yanıtındaki yalıtım: gvisor (sunucu) | runc-dev (yerel)."""
        return "runsc" if self._images.runtime_class == "gvisor" else "runc"

    @property
    def egress_available(self) -> bool:
        return False                                             # adım 4

    async def open(self, tenant_id: UUID, limits: Limits, concurrency: int,
                   domains: list[str] | None = None) -> Opened:
        clamped, tenant = limits.clamped(self._caps), str(tenant_id)
        namespace, pool = k8s.namespace_of(tenant), k8s.template_name(clamped, self._images)
        concurrency = max(1, concurrency)
        if (namespace, pool, concurrency) not in self._ready:
            await self._cluster.ensure(namespace, [
                k8s.namespace(tenant), k8s.quota(tenant, clamped, concurrency, self._pool),
                k8s.template(tenant, clamped, self._images),
                k8s.warm_pool(tenant, clamped, self._images, self._pool)], keep=pool)
            self._ready.add((namespace, pool, concurrency))
        if await self._cluster.active(namespace) >= concurrency:
            raise AppError("sandbox_busy", 429, "Eşzamanlı sandbox sınırı dolu; biraz sonra tekrar dene")
        name = "s-" + secrets.token_hex(12)
        await self._cluster.claim(namespace, pool, name, clamped.ttl_s, {k8s.TENANT_LABEL: tenant})
        log.info("sandbox.opened", extra={"runtime": self.runtime, "memory_mb": clamped.memory_mb, "network": False,
                                          "domains": len(domains or []), "backend": "agent-sandbox"})
        return Opened(name)

    async def exec(self, tenant_id: UUID, session_id: str, argv: list[str], timeout_s: int | None) -> ExecResult:
        timeout = max(1, min(timeout_s or self._caps.exec_timeout_s, self._caps.exec_timeout_s))
        started = time.monotonic()
        code, out, err, timed_out = await self._cluster.run(self._ns(tenant_id, session_id), session_id,
                                                            shlex.join(argv), timeout)
        stdout, cut1 = clip(out.encode(), self._max_output)
        stderr, cut2 = clip(err.encode(), self._max_output // 2)
        if code == 137 and not timed_out:
            stderr += "\n(süreç öldürüldü: büyük olasılıkla bellek sınırı aşıldı)"
        duration = int((time.monotonic() - started) * 1000)
        log.info("sandbox.exec", extra={"exit_code": code, "duration_ms": duration, "timed_out": timed_out})
        return ExecResult(code, stdout, stderr, duration, timed_out, cut1 or cut2)

    async def put_files(self, tenant_id: UUID, session_id: str, files: dict[str, bytes]) -> list[str]:
        namespace, written = self._ns(tenant_id, session_id), []
        for path, data in files.items():
            if len(data) > self._max_file:
                raise AppError("sandbox_file_too_large", 413, "Dosya sınırı aşıldı")
            full = _checked(path)
            await self._cluster.write(namespace, session_id, _relative(full), data)
            written.append(full)
        return written

    async def get_file(self, tenant_id: UUID, session_id: str, path: str) -> bytes | None:
        namespace, full = self._ns(tenant_id, session_id), _checked(path)
        code, out, _, _ = await self._cluster.run(namespace, session_id, shlex.join(["stat", "-c", "%s", full]), 15)
        size = int(out.strip()) if code == 0 and out.strip().isdigit() else -1
        if size < 0:
            return None
        if size > self._max_file:
            raise AppError("sandbox_file_too_large", 413, "Dosya sınırı aşıldı")
        return await self._cluster.read(namespace, session_id, _relative(full))

    async def list_files(self, tenant_id: UUID, session_id: str, path: str) -> list[tuple[str, int]]:
        full = _checked(path or ".")
        argv = [a.replace("{path}", full) for a in LIST_SCRIPT]
        _, out, _, _ = await self._cluster.run(self._ns(tenant_id, session_id), session_id, shlex.join(argv), 15)
        base = full[len(WORKSPACE):].lstrip("/")
        files: list[tuple[str, int]] = []
        for line in out.splitlines()[:500]:
            size, _, rel = line.partition("\t")
            if rel and size.isdigit():
                files.append(((base + "/" if base else "") + rel, int(size)))
        return files

    async def close(self, tenant_id: UUID, session_id: str) -> None:
        await self._cluster.release(self._ns(tenant_id, session_id), session_id)

    async def sweep(self) -> int:
        return 0                     # süre sınırı claim'in kendisinde (`shutdownTime`), denetleyici siler

    async def probe(self) -> None:
        """Açılış: küme erişilebilir mi (yetki ve agent-sandbox kurulu mu); yoksa servis başlamaz."""
        await self._cluster.active(k8s.namespace_of(str(UUID(int=0))))

    @staticmethod
    def _ns(tenant_id: UUID, session_id: str) -> str:
        if not session_id.startswith("s-") or len(session_id) != 26 or not session_id[2:].isalnum():
            raise AppError("sandbox_session_not_found", 404, "Sandbox oturumu yok ya da süresi doldu")
        return k8s.namespace_of(str(tenant_id))                 # başka kurumun oturumu kendi alanında aranır: yok


def _checked(path: str) -> str:
    try:
        return workspace_path(path)
    except PathError as exc:
        raise AppError("validation_error", 422, str(exc)) from None


def _relative(full: str) -> str:
    return full[len(WORKSPACE):].lstrip("/") or "."
