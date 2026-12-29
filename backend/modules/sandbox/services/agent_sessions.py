"""Sandbox oturumları agent-sandbox ile (M1; ADR-042'nin Docker yolu adım 6'da kalktı): yaşam döngüsü, komut ve
dosya agent-sandbox'ta (denetleyici + SDK + `sandboxd`).

Oturum = kurumun namespace'inde hazır havuzdan bir claim; kimlik claim adı (tahmin edilemez). Durum Kubernetes'te:
her sandbox-service kopyası her oturumu çözer, kurum sayacı claim sayısı + kota (`ResourceQuota`). Kurumun alanı
(namespace, kota, şablon, havuz) ilk kullanımda ve sınır değişince kurulur. İçerik loglanmaz; yalnızca süre, çıkış
kodu, zaman aşımı.

Ağlı oturum (ADR-053, M1 adım 4): kurumun izin listesi imzalı belirteçte (`domain/egress.sign`), belirteç claim'in
ortamında (`HTTPS_PROXY`); ağlı şablonun çıkışı yalnızca vekile (DNS yok), havuzsuz (K5). Vekil yapılandırılmamışsa
oturum ağsızdır (`network=False`).

Zaman aşımında o ana kadarki çıktı dönmez (`sandboxd`, çıkış 124); bellek taşması `sandboxd`'yi de düşürebilir —
Kubernetes yeniden başlatır, dosyalar kalır (M1 §7).
"""
from __future__ import annotations

import logging
import secrets
import shlex
import time
from collections.abc import Callable
from dataclasses import dataclass
from uuid import UUID

from hisar_core.errors import AppError
from modules.sandbox.contract import ExecOutcome, WorkspaceSpec
from modules.sandbox.domain import k8s
from modules.sandbox.domain.egress import sign
from modules.sandbox.domain.spec import WORKSPACE, Limits, Network, PathError, clip, workspace_path
from modules.sandbox.ports import SandboxCluster
from modules.sandbox.services.workspace_archive import WorkspaceArchives

log = logging.getLogger("hisar.sandbox")
CODE_TTL_S = 90                                          # kod oturumunun ömrü; koşu yaşadıkça yenilenir (CAK)
LIST_SCRIPT = ["find", "{path}", "-maxdepth", "4", "-type", "f", "-not", "-path", "*/.hisar/*", "-printf", "%s\t%P\n"]


WORKSPACE_PREFIX = "w-"                                   # konuşmanın kalıcı alanı: w-<konuşma kimliği>
BROWSER_PREFIX = "b-"                                     # konuşmaya bağlı tarayıcı: b-<24 onaltılık anahtar> (TA)
TRANSIENT_PREFIX = "s-"                                   # geçici oturum: s-<24 onaltılık>
TRANSIENT_ID_BYTES = 12
TRANSIENT_ID_LEN = len(TRANSIENT_PREFIX) + 2 * TRANSIENT_ID_BYTES       # geçici ve tarayıcı oturumu (26)
PERSISTENT_ID_LEN = len(WORKSPACE_PREFIX) + 32                          # w-<UUID onaltılık> (34)
OOM_KILLED_EXIT = 137                                     # 128 + SIGKILL: çekirdek bellek sınırında öldürdü
MCP_SESSION = "hisar.io/mcp-session"                      # claim üst verisi: tarayıcının MCP oturumu (TA)
WORKSPACE_MB_LABEL = "hisar.io/workspace-mb"             # claim etiketi: kapanışta ölçülecek sınır
WORKSPACE_TTL_LABEL = "hisar.io/workspace-ttl"            # claim etiketi: askıda kalma süresi (saniye)


@dataclass(frozen=True)
class Opened:
    id: str
    network: bool = False
    persistent: bool = False
    resumed: bool = False         # konuşmaya bağlı tarayıcı açık bulundu: sayfa durumu sürüyor (TA)


@dataclass(frozen=True)
class Egress:
    """Kümedeki çıkış vekili (M1 adım 4): sabit küme IP'si:port (sandbox'ta DNS yok) + belirteç anahtarı."""
    proxy_addr: str
    secret: str


class AgentSandboxSessions:
    def __init__(self, cluster: SandboxCluster, images: k8s.Images, caps: Limits, max_output: int, max_file: int,
                 pool: int = 1, egress: Egress | None = None, clock: Callable[[], float] = time.time,
                 code_life_s: int = 3000) -> None:
        """`code_life_s`: kod oturumunun yenilemeyle de aşılamayan ömrü (platform ayarı, en uzun koşu)."""
        self._cluster, self._images, self._caps, self._pool = cluster, images, caps, pool
        self._egress, self._clock = egress, clock
        self._max_output, self._max_file = max_output, max_file
        self._code_life = code_life_s
        self.archives = WorkspaceArchives(cluster, max_file)
        self._ready: set[tuple[str, str, int, int]] = set()     # (kurum, şablon, eşzamanlılık, sayı): kuruldu

    @property
    def runtime(self) -> str:
        """Sağlık ve oturum yanıtındaki yalıtım: gvisor (sunucu) | runc-dev (yerel)."""
        return "runsc" if self._images.runtime_class == "gvisor" else "runc"

    @property
    def egress_available(self) -> bool:
        return self._egress is not None

    @property
    def browser_available(self) -> bool:
        """Tarayıcılı oturum (TA): tarayıcı imajı ve çıkış vekili tanımlı (tarayıcı ağsız açılmaz)."""
        return self._images.browser is not None and self._egress is not None

    async def open(self, tenant_id: UUID, limits: Limits, concurrency: int,
                   domains: list[str] | None = None, workspace: WorkspaceSpec | None = None,
                   *, browser: bool = False, key: str | None = None) -> Opened:
        started, clamped, tenant = time.monotonic(), limits.clamped(self._caps), str(tenant_id)
        namespace, concurrency = k8s.namespace_of(tenant), max(1, concurrency)
        await self._space(tenant, clamped, concurrency, workspace)
        if await self._cluster.active(namespace) >= concurrency:
            raise AppError("sandbox_busy", 429, "Eşzamanlı sandbox sınırı dolu; biraz sonra tekrar dene")
        network = bool(domains) and self._egress is not None
        if browser and not self.browser_available:
            raise AppError("browser_disabled", 503,
                           "Tarayıcı bu kurulumda kapalı (tarayıcı imajı ya da çıkış vekili yok)")
        if browser and not network:
            raise AppError("browser_not_configured", 409, "Tarayıcı açılamadı: kurumun izin verdiği alan adı yok")
        if browser and not k8s.browser_fits(clamped):
            raise AppError("browser_not_configured", 409, "Tarayıcı için kurumun sandbox sınırı küçük "
                           f"(en az {k8s.BROWSER_MIN[0]} mCPU, {k8s.BROWSER_MIN[1]} MiB)")
        # Belirteç her çalıştırmada yenilenir (kalıcı alanda sürdürmede de): izin listesi sonraki çalıştırmada geçerli
        env = self._proxy_env(tenant_id, domains or [], clamped.ttl_s) if network else None
        opened = await self._workspace(namespace, tenant, clamped, network=network, env=env, ws=workspace) \
            if workspace and not browser else None
        if browser and key:                 # konuşmaya bağlı tarayıcı (TA): onay beklerken açık kalan pod sürer
            opened = await self._resume_browser(namespace, BROWSER_PREFIX + key, network=network, ttl_s=clamped.ttl_s)
        if opened is None and browser and key:
            name = BROWSER_PREFIX + key
            await self._cluster.claim(namespace, k8s.template_name(clamped, self._images, network=network,
                                                                   browser=browser),
                                      name, clamped.ttl_s, {k8s.TENANT_LABEL: tenant}, env)
            opened = Opened(name, network)
        if opened is None:
            name = TRANSIENT_PREFIX + secrets.token_hex(TRANSIENT_ID_BYTES)
            await self._cluster.claim(namespace, k8s.template_name(clamped, self._images, network=network,
                                                                   browser=browser),
                                      name, clamped.ttl_s if browser else min(CODE_TTL_S, clamped.ttl_s),
                                      {k8s.TENANT_LABEL: tenant}, env)
            opened = Opened(name, network)
        log.info("sandbox.opened", extra={"open_ms": round((time.monotonic() - started) * 1000),
                                          "pooled": self._pool > 0 and not network and not opened.persistent,
                                          "runtime": self.runtime, "memory_mb": clamped.memory_mb, "network": network,
                                          "domains": len(domains or []), "backend": "agent-sandbox",
                                          "persistent": opened.persistent, "browser": browser})
        return opened

    async def renew(self, tenant_id: UUID, session_id: str) -> None:
        """Süren koşunun kod oturumu (CAK): ömür yeniden `CODE_TTL_S`, açılıştan `code_life_s` sonrasını geçemez.
        Süreyi çağıran belirlemez; silinen ya da ömrü dolan oturum dirilmez."""
        namespace = self._ns(tenant_id, session_id)
        age = await self._cluster.age_s(namespace, session_id) if session_id.startswith(TRANSIENT_PREFIX) else None
        left = self._code_life - age if age is not None else 0
        if left < 1:
            raise AppError("sandbox_session_not_found", 404, "Sandbox oturumu yok ya da süresi doldu")
        await self._cluster.renew(namespace, session_id, min(CODE_TTL_S, int(left)))

    async def pack(self, tenant_id: UUID, session_id: str, max_bytes: int) -> bytes:
        return await self.archives.pack(self._ns(tenant_id, session_id), session_id, max_bytes)

    async def unpack(self, tenant_id: UUID, session_id: str, data: bytes) -> None:
        await self.archives.unpack(self._ns(tenant_id, session_id), session_id, data)

    async def _resume_browser(self, namespace: str, name: str, *, network: bool, ttl_s: int) -> Opened | None:
        state = await self._cluster.state(namespace, name)
        if state is None:
            return None
        if state[0] != "Running":            # askıda / hazır değil: tarayıcı durumu yok, yeniden açılır
            await self._cluster.release(namespace, name)
            return None
        await self._cluster.renew(namespace, name, ttl_s)
        return Opened(name, network, resumed=True)

    async def browser_session(self, tenant_id: UUID, session_id: str) -> str | None:
        """Pod'daki MCP oturumunun kimliği (geçit her isteğe ekler; harness'ın bağlantısı koşu boyunca açık değil)."""
        return (await self._cluster.annotations(self._ns(tenant_id, session_id), session_id)).get(MCP_SESSION)

    async def remember_browser_session(self, tenant_id: UUID, session_id: str, mcp_session: str) -> None:
        await self._cluster.annotate(self._ns(tenant_id, session_id), session_id, {MCP_SESSION: mcp_session})

    async def browser_url(self, tenant_id: UUID, session_id: str) -> str:
        """Tarayıcılı oturumun MCP ucu (pod adresi; ağ politikası yalnızca bu servise açar)."""
        ip = await self._cluster.pod_ip(self._ns(tenant_id, session_id), session_id)
        host = f"[{ip}]" if ":" in ip else ip
        return f"http://{host}:{k8s.BROWSER_PORT}/mcp"

    def _proxy_env(self, tenant_id: UUID, domains: list[str], ttl_s: int) -> dict[str, str]:
        # Belirteç bu çalıştırmayla biter + süpürme payı; izin listesi içinde, imzalı
        egress = self._egress
        if egress is None:
            raise RuntimeError("çıkış vekili yapılandırılmadı")
        token = sign(egress.secret, list(domains), int(self._clock()) + ttl_s + 60, tenant_id.hex[:8])
        return dict(e.split("=", 1) for e in Network(egress.proxy_addr, token).env())

    async def _workspace(self, namespace: str, tenant: str, limits: Limits, *, network: bool,
                         env: dict[str, str] | None, ws: WorkspaceSpec) -> Opened | None:
        """Konuşmanın alanı: yoksa kalıcı alanlı şablondan açılır, askıdaysa sürdürülür (aynı disk). Kurumun alan
        sayısı doluysa None: oturum geçici açılır (cevap düşmez; çağıran alanı saklamaz)."""
        # Açıkken süre = çalıştırmanın süresi (çöken çalıştırmanın alanı kota tutmaz); askıda alanın süresi (close)
        name = WORKSPACE_PREFIX + ws.id.hex
        state = await self._cluster.state(namespace, name)
        if state is None:
            try:
                await self._cluster.claim(
                    namespace, k8s.template_name(limits, self._images, network=network, workspace_mb=ws.max_mb), name,
                    limits.ttl_s,
                    {k8s.TENANT_LABEL: tenant, WORKSPACE_MB_LABEL: str(ws.max_mb),
                     WORKSPACE_TTL_LABEL: str(ws.ttl_s)}, env)
            except AppError as exc:
                if exc.code != "sandbox_busy":
                    raise
                log.warning("sandbox.workspace_unavailable", extra={"reason": "quota_or_capacity"})
                await self._cluster.release(namespace, name)
                return None
        elif state[0] == "Suspended":
            await self._cluster.resume(namespace, name, limits.ttl_s, env)
        else:
            raise AppError("sandbox_busy", 429, "Bu konuşmanın çalışma alanı başka bir çalıştırmada açık")
        return Opened(name, network, persistent=True)

    async def _space(self, tenant: str, limits: Limits, concurrency: int, ws: WorkspaceSpec | None) -> None:
        """Kurumun alanı ilk kullanımda ve sınır değişince (bu kopya için bir kez): ağsız şablon + havuz; vekil
        yapılandırılmışsa ağlı şablon; kalıcı alan isteniyorsa ikisinin kalıcı eşi (havuzsuz); kota hepsini sayar."""
        mb, count = (ws.max_mb, ws.max_count) if ws else (None, 0)
        key = (tenant, k8s.template_name(limits, self._images, network=False, workspace_mb=mb), concurrency, count)
        if key in self._ready:
            return
        objects = [k8s.namespace(tenant), k8s.quota(tenant, limits, concurrency, self._pool, count)]
        keep: set[str] = set()
        for network, workspace_mb in k8s.variants(network_enabled=self._egress is not None, workspace_mb=mb):
            objects.append(k8s.template(tenant, limits, self._images, network=network, workspace_mb=workspace_mb))
            replicas = self._pool if not network and not workspace_mb else 0
            objects.append(k8s.warm_pool(tenant, limits, self._images, replicas, network=network,
                                         workspace_mb=workspace_mb))
            keep.add(k8s.template_name(limits, self._images, network=network, workspace_mb=workspace_mb))
        if self.browser_available and k8s.browser_fits(limits):   # tarayıcılı şablon (TA): ağlı, geçici, havuzsuz
            objects.append(k8s.template(tenant, limits, self._images, network=True, workspace_mb=None, browser=True))
            objects.append(k8s.warm_pool(tenant, limits, self._images, 0, network=True, workspace_mb=None,
                                         browser=True))
            keep.add(k8s.template_name(limits, self._images, network=True, workspace_mb=None, browser=True))
        await self._cluster.ensure(k8s.namespace_of(tenant), objects, keep=keep)
        self._ready.add(key)

    async def exec(self, tenant_id: UUID, session_id: str, argv: list[str], timeout_s: int | None) -> ExecOutcome:
        timeout = max(1, min(timeout_s or self._caps.exec_timeout_s, self._caps.exec_timeout_s))
        started = time.monotonic()
        code, out, err, timed_out = await self._cluster.run(self._ns(tenant_id, session_id), session_id,
                                                            shlex.join(argv), timeout)
        stdout, cut1 = clip(out.encode(), self._max_output)
        stderr, cut2 = clip(err.encode(), self._max_output // 2)
        if code == OOM_KILLED_EXIT and not timed_out:
            stderr += "\n(süreç öldürüldü: büyük olasılıkla bellek sınırı aşıldı)"
        duration = int((time.monotonic() - started) * 1000)
        log.info("sandbox.exec", extra={"exit_code": code, "duration_ms": duration, "timed_out": timed_out})
        return ExecOutcome(code, stdout, stderr, duration, timed_out, cut1 or cut2)

    async def put_files(self, tenant_id: UUID, session_id: str, files: dict[str, bytes]) -> list[str]:
        namespace, written = self._ns(tenant_id, session_id), list[str]()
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
        return await self._cluster.read(namespace, session_id, _relative(full), self._max_file)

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
        """Geçici oturum silinir. Kalıcı alan ölçülür (TL: çalıştırma sonunda): sınırın altındaysa askıya alınır
        (disk kalır, süre yenilenir), aşıyorsa saklanmaz (bugünkü "fazla büyük alan saklanmaz" gibi)."""
        namespace = self._ns(tenant_id, session_id)
        if not session_id.startswith(WORKSPACE_PREFIX):
            await self._cluster.release(namespace, session_id)
            return
        state = await self._cluster.state(namespace, session_id)
        if state is None:
            return
        max_mb = int(state[1].get(WORKSPACE_MB_LABEL, "0") or 0)
        code, out, _, _ = await self._cluster.run(namespace, session_id, shlex.join(["du", "-sk", WORKSPACE]), 30)
        used_kb = int(out.split()[0]) if code == 0 and out.split() and out.split()[0].isdigit() else -1
        if used_kb < 0 or used_kb > max_mb * 1024:
            log.warning("sandbox.workspace_dropped", extra={"kb": used_kb, "max_mb": max_mb})
            await self._cluster.release(namespace, session_id)
            return
        ttl = int(state[1].get(WORKSPACE_TTL_LABEL, "0") or 0) or 86400
        await self._cluster.suspend(namespace, session_id, ttl)

    async def probe(self) -> None:
        """Açılış: küme erişilebilir mi (yetki ve agent-sandbox kurulu mu); yoksa servis başlamaz."""
        await self._cluster.active(k8s.namespace_of(str(UUID(int=0))))

    @staticmethod
    def _ns(tenant_id: UUID, session_id: str) -> str:
        transient = session_id.startswith((TRANSIENT_PREFIX, BROWSER_PREFIX)) and len(session_id) == TRANSIENT_ID_LEN
        persistent = session_id.startswith(WORKSPACE_PREFIX) and len(session_id) == PERSISTENT_ID_LEN
        if not (transient or persistent) or not session_id[2:].isalnum():
            raise AppError("sandbox_session_not_found", 404, "Sandbox oturumu yok ya da süresi doldu")
        return k8s.namespace_of(str(tenant_id))                 # başka kurumun oturumu kendi alanında aranır: yok


def _checked(path: str) -> str:
    try:
        return workspace_path(path)
    except PathError as exc:
        raise AppError("validation_error", 422, str(exc)) from None


def _relative(full: str) -> str:
    return full[len(WORKSPACE):].lstrip("/") or "."
