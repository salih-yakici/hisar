"""Sandbox oturumları (ADR-042): kiracı başına eşzamanlılık, komut, dosya giriş / çıkış, kapanış ve süpürme.

Oturum = bir kısa ömürlü konteyner. Kimlik (oturum id) tahmin edilemez; her çağrı kiracı kimliğini taşır ve
oturumun kiracısıyla eşleşmezse "yok" sayılır. İçerik (kod, çıktı, dosya) loglanmaz — yalnızca süre, çıkış kodu,
zaman aşımı, bellek aşımı.
"""
from __future__ import annotations

import base64
import logging
import secrets
import time
from collections import defaultdict
from dataclasses import dataclass, field
from uuid import UUID

from hisar_core.errors import AppError
from modules.sandbox.domain.egress import sign
from modules.sandbox.domain.spec import (
    READ_CHUNK_BYTES,
    READ_SCRIPT,
    SIZE_SCRIPT,
    WORKSPACE,
    WRITE_SCRIPT,
    Limits,
    Network,
    PathError,
    clip,
    container_spec,
    demux,
    exec_body,
    workspace_path,
    write_batches,
)
from modules.sandbox.ports import Docker

log = logging.getLogger("hisar.sandbox")


@dataclass
class Session:
    id: str
    tenant_id: UUID
    container_id: str
    limits: Limits
    started: float = field(default_factory=time.monotonic)
    network: bool = False


@dataclass(frozen=True)
class ExecResult:
    exit_code: int | None
    stdout: str
    stderr: str
    duration_ms: int
    timed_out: bool
    truncated: bool


@dataclass(frozen=True)
class EgressConfig:
    """Ağ çıkışı (ADR-053): iç Docker ağı, vekilin o ağdaki adresi, belirteç anahtarı."""
    network: str
    proxy_addr: str
    secret: str


class SessionService:
    def __init__(self, docker: Docker, image: str, runtime: str, caps: Limits, max_output: int,
                 max_file: int, egress: EgressConfig | None = None, clock=time.time) -> None:
        self._docker, self._image, self._runtime, self._caps = docker, image, runtime, caps
        self._max_output, self._max_file = max_output, max_file
        self._egress, self._clock = egress, clock
        self._sessions: dict[str, Session] = {}
        self._per_tenant: dict[UUID, int] = defaultdict(int)

    @property
    def runtime(self) -> str:
        return self._runtime

    @property
    def egress_available(self) -> bool:
        return self._egress is not None

    async def open(self, tenant_id: UUID, limits: Limits, concurrency: int,
                   domains: list[str] | None = None, workspace=None) -> Session:
        """`domains`: kurumun izin listesi (asistanda ağ açıksa). Boşsa ya da çıkış yapılandırılmamışsa ağsız.
        `workspace` (kalıcı alan) Docker yolunda yok: çağıran alanı kendisi saklar (`persistent=False`)."""
        self._expire()
        if self._per_tenant[tenant_id] >= max(1, concurrency):
            raise AppError("sandbox_busy", 429, "Eşzamanlı sandbox sınırı dolu; biraz sonra tekrar dene")
        clamped = limits.clamped(self._caps)
        hint = tenant_id.hex[:8]
        network = None
        if domains and self._egress is not None:
            # Belirteç oturumla biter (+ süpürme payı); izin listesi içinde, imzalı
            token = sign(self._egress.secret, domains, int(self._clock()) + clamped.ttl_s + 60, hint)
            network = Network(self._egress.network, self._egress.proxy_addr, token)
        self._per_tenant[tenant_id] += 1
        try:
            cid = await self._docker.create(container_spec(self._image, self._runtime, clamped, hint, network))
            await self._docker.start(cid)
        except Exception:
            self._per_tenant[tenant_id] -= 1
            raise
        session = Session(secrets.token_urlsafe(18), tenant_id, cid, clamped, network=network is not None)
        self._sessions[session.id] = session
        log.info("sandbox.opened", extra={"runtime": self._runtime, "memory_mb": clamped.memory_mb,
                                          "network": session.network, "domains": len(domains or [])})
        return session

    def _get(self, tenant_id: UUID, session_id: str) -> Session:
        session = self._sessions.get(session_id)
        if session is None or session.tenant_id != tenant_id:
            raise AppError("sandbox_session_not_found", 404, "Sandbox oturumu yok ya da süresi doldu")
        if time.monotonic() - session.started > session.limits.ttl_s:
            raise AppError("sandbox_session_not_found", 404, "Sandbox oturumunun süresi doldu")
        return session

    async def exec(self, tenant_id: UUID, session_id: str, argv: list[str], timeout_s: int | None) -> ExecResult:
        session = self._get(tenant_id, session_id)
        timeout = max(1, min(timeout_s or session.limits.exec_timeout_s, session.limits.exec_timeout_s))
        started = time.monotonic()
        raw, code = await self._docker.exec(session.container_id, exec_body(argv, timeout),
                                            self._max_output * 4, timeout + 10)
        out, err = demux(raw)
        stdout, cut1 = clip(out, self._max_output)
        stderr, cut2 = clip(err, self._max_output // 2)
        timed_out = code == 137 and time.monotonic() - started >= timeout - 0.5
        if code == 137 and not timed_out:
            stderr += "\n(süreç öldürüldü: büyük olasılıkla bellek sınırı aşıldı)"
        duration = int((time.monotonic() - started) * 1000)
        log.info("sandbox.exec", extra={"exit_code": code, "duration_ms": duration, "timed_out": timed_out})
        return ExecResult(code, stdout, stderr, duration, timed_out, cut1 or cut2)

    async def put_files(self, tenant_id: UUID, session_id: str, files: dict[str, bytes]) -> list[str]:
        """Dosyaları /workspace altına yazar (exec ile, parça parça; arşiv API'si tmpfs'e yazamaz)."""
        session = self._get(tenant_id, session_id)
        written: list[str] = []
        for path, data in files.items():
            if len(data) > self._max_file:
                raise AppError("sandbox_file_too_large", 413, "Dosya sınırı aşıldı")
            full = _checked(path)
            for i, env in enumerate(write_batches(data)):
                raw, code = await self._docker.exec(
                    session.container_id, exec_body(["python", "-c", WRITE_SCRIPT, full, "wb" if i == 0 else "ab"],
                                                    30, env), 64_000, 40)
                if code != 0:
                    raise AppError("sandbox_write_failed", 422, "Dosya yazılamadı (alan dolu olabilir)")
            written.append(full)
        return written

    async def get_file(self, tenant_id: UUID, session_id: str, path: str) -> bytes | None:
        session = self._get(tenant_id, session_id)
        full = _checked(path)
        raw, _ = await self._docker.exec(session.container_id, exec_body(["python", "-c", SIZE_SCRIPT, full], 15),
                                         4096, 25)
        out = demux(raw)[0].decode().strip()
        size = int(out) if out.lstrip("-").isdigit() else -1
        if size < 0:
            return None
        if size > self._max_file:
            raise AppError("sandbox_file_too_large", 413, "Dosya sınırı aşıldı")
        data = bytearray()
        for offset in range(0, max(size, 1), READ_CHUNK_BYTES):
            raw, code = await self._docker.exec(
                session.container_id,
                exec_body(["python", "-c", READ_SCRIPT, full, str(offset), str(READ_CHUNK_BYTES)], 30),
                READ_CHUNK_BYTES * 2, 40)
            if code != 0:
                return None
            data.extend(base64.b64decode(demux(raw)[0]))
        return bytes(data[:size])

    async def list_files(self, tenant_id: UUID, session_id: str, path: str) -> list[tuple[str, int]]:
        """(/workspace'e göre yol, boyut). Gizli klasör (.hisar) hariç."""
        session = self._get(tenant_id, session_id)
        full = _checked(path or ".")
        raw, _ = await self._docker.exec(
            session.container_id,
            exec_body(["find", full, "-maxdepth", "4", "-type", "f", "-not", "-path", "*/.hisar/*",
                       "-printf", "%s\t%P\n"], 15), 256_000, 25)
        out, _ = demux(raw)
        files: list[tuple[str, int]] = []
        base = full[len(WORKSPACE):].lstrip("/")
        for line in out.decode("utf-8", errors="replace").splitlines()[:500]:
            size, _, rel = line.partition("\t")
            if rel and size.isdigit():
                files.append(((base + "/" if base else "") + rel, int(size)))
        return files

    async def close(self, tenant_id: UUID, session_id: str) -> None:
        session = self._sessions.get(session_id)
        if session is None or session.tenant_id != tenant_id:
            return
        await self._drop(session)

    async def _drop(self, session: Session) -> None:
        self._sessions.pop(session.id, None)
        self._per_tenant[session.tenant_id] = max(0, self._per_tenant[session.tenant_id] - 1)
        try:
            await self._docker.remove(session.container_id)
        except Exception:  # noqa: BLE001 — konteyner süre dolunca kendiliğinden biter (sleep + AutoRemove)
            log.warning("sandbox.remove_failed", exc_info=True)

    def _expire(self) -> None:
        """Süresi dolan oturumlar sayımdan düşer (konteyner sleep bitince kendiliğinden silinir)."""
        now = time.monotonic()
        for s in [s for s in self._sessions.values() if now - s.started > s.limits.ttl_s]:
            self._sessions.pop(s.id, None)
            self._per_tenant[s.tenant_id] = max(0, self._per_tenant[s.tenant_id] - 1)

    async def sweep(self) -> int:
        """Açılışta: önceki süreçten kalan sandbox konteynerleri silinir (bu süreç onları tanımaz)."""
        known = {s.container_id for s in self._sessions.values()}
        stale = [c["Id"] for c in await self._docker.list() if c.get("Id") not in known]
        for cid in stale:
            try:
                await self._docker.remove(cid)
            except Exception:  # noqa: BLE001 — biri silinemezse diğerleri denenir; kalan görünür olsun
                log.warning("sandbox.stale_remove_failed", extra={"container": cid[:12]}, exc_info=True)
                continue
        return len(stale)

    async def probe(self) -> None:
        """Açılış denetimi: imaj ve çalışma zamanı gerçekten konteyner açabiliyor mu (runsc yoksa servis başlamaz)."""
        tiny = Limits(100, 64, 16, 8, 5, 30)
        cid = await self._docker.create(container_spec(self._image, self._runtime, tiny, "probe"))
        try:
            await self._docker.start(cid)
            raw, code = await self._docker.exec(cid, exec_body(["python", "-c", "print('ok')"], 10), 1024, 20)
            if code != 0 or b"ok" not in demux(raw)[0]:
                raise RuntimeError("sandbox probe: python çalışmadı")
        finally:
            await self._docker.remove(cid)


def _checked(path: str) -> str:
    try:
        return workspace_path(path)
    except PathError as exc:
        raise AppError("validation_error", 422, str(exc)) from None
