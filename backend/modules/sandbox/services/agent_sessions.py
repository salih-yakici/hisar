"""Sandbox oturumları agent-sandbox ile (M1 adım 3; `SANDBOX_BACKEND=agent-sandbox`): Docker oturum servisiyle aynı
yüz (`SessionService`), yaşam döngüsü, komut ve dosya agent-sandbox'ta.

Oturum = kurumun namespace'inde hazır havuzdan bir claim; kimlik claim adı (tahmin edilemez). Durum Kubernetes'te:
her sandbox-service kopyası her oturumu çözer, kurum sayacı claim sayısı + kota (`ResourceQuota`). Kurumun alanı
(namespace, kota, şablon, havuz) ilk kullanımda ve sınır değişince kurulur. İçerik loglanmaz; yalnızca süre, çıkış
kodu, zaman aşımı.

Ağlı oturum (ADR-053, M1 adım 4): kurumun izin listesi imzalı belirteçte (`domain/egress.sign`), belirteç claim'in
ortamında (`HTTPS_PROXY`); ağlı şablonun çıkışı yalnızca vekile (DNS yok), havuzsuz (K5). Vekil yapılandırılmamışsa
oturum ağsızdır (`network=False`, Docker yolundaki gibi).

Bugünkü Docker yolundan farklar: zaman aşımında o ana kadarki çıktı dönmez (`sandboxd`, çıkış 124); bellek taşması
`sandboxd`'yi de düşürebilir — Kubernetes yeniden başlatır, dosyalar kalır (M1 §7).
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
from modules.sandbox.domain.egress import sign
from modules.sandbox.domain.spec import WORKSPACE, Limits, Network, PathError, clip, workspace_path
from modules.sandbox.ports import SandboxCluster
from modules.sandbox.services.sessions import ExecResult

log = logging.getLogger("hisar.sandbox")
LIST_SCRIPT = ["find", "{path}", "-maxdepth", "4", "-type", "f", "-not", "-path", "*/.hisar/*", "-printf", "%s\t%P\n"]


@dataclass(frozen=True)
class Opened:
    id: str
    network: bool = False


@dataclass(frozen=True)
class Egress:
    """Kümedeki çıkış vekili (M1 adım 4): sabit küme IP'si:port (sandbox'ta DNS yok) + belirteç anahtarı."""
    proxy_addr: str
    secret: str


class AgentSandboxSessions:
    def __init__(self, cluster: SandboxCluster, images: k8s.Images, caps: Limits, max_output: int, max_file: int,
                 pool: int = 1, egress: Egress | None = None, clock=time.time) -> None:
        self._cluster, self._images, self._caps, self._pool = cluster, images, caps, pool
        self._egress, self._clock = egress, clock
        self._max_output, self._max_file = max_output, max_file
        self._ready: set[tuple[str, str, int]] = set()          # (kurum, şablon, eşzamanlılık): kuruldu

    @property
    def runtime(self) -> str:
        """Sağlık ve oturum yanıtındaki yalıtım: gvisor (sunucu) | runc-dev (yerel)."""
        return "runsc" if self._images.runtime_class == "gvisor" else "runc"

    @property
    def egress_available(self) -> bool:
        return self._egress is not None

    async def open(self, tenant_id: UUID, limits: Limits, concurrency: int,
                   domains: list[str] | None = None) -> Opened:
        clamped, tenant = limits.clamped(self._caps), str(tenant_id)
        namespace, concurrency = k8s.namespace_of(tenant), max(1, concurrency)
        await self._space(tenant, clamped, concurrency)
        if await self._cluster.active(namespace) >= concurrency:
            raise AppError("sandbox_busy", 429, "Eşzamanlı sandbox sınırı dolu; biraz sonra tekrar dene")
        network = bool(domains) and self._egress is not None
        env = None
        if network:
            # Belirteç oturumla biter (+ süpürme payı); izin listesi içinde, imzalı (Docker yoluyla aynı)
            token = sign(self._egress.secret, list(domains), int(self._clock()) + clamped.ttl_s + 60, tenant_id.hex[:8])
            env = dict(e.split("=", 1) for e in Network("", self._egress.proxy_addr, token).env())
        name = "s-" + secrets.token_hex(12)
        await self._cluster.claim(namespace, k8s.template_name(clamped, self._images, network), name, clamped.ttl_s,
                                  {k8s.TENANT_LABEL: tenant}, env)
        log.info("sandbox.opened", extra={"runtime": self.runtime, "memory_mb": clamped.memory_mb, "network": network,
                                          "domains": len(domains or []), "backend": "agent-sandbox"})
        return Opened(name, network)

    async def _space(self, tenant: str, limits: Limits, concurrency: int) -> None:
        """Kurumun alanı ilk kullanımda ve sınır değişince (bu kopya için bir kez): ağsız şablon + havuz, vekil
        yapılandırılmışsa ağlı şablon + boş havuz; kota ikisini birlikte sayar."""
        plain = k8s.template_name(limits, self._images)
        if (tenant, plain, concurrency) in self._ready:
            return
        objects = [k8s.namespace(tenant), k8s.quota(tenant, limits, concurrency, self._pool),
                   k8s.template(tenant, limits, self._images), k8s.warm_pool(tenant, limits, self._images, self._pool)]
        keep = {plain}
        if self._egress is not None:
            objects += [k8s.template(tenant, limits, self._images, network=True),
                        k8s.warm_pool(tenant, limits, self._images, 0, network=True)]
            keep.add(k8s.template_name(limits, self._images, network=True))
        await self._cluster.ensure(k8s.namespace_of(tenant), objects, keep=keep)
        self._ready.add((tenant, plain, concurrency))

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
