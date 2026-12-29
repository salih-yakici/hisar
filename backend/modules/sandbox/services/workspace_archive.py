"""Konuşmanın çalışma alanı arşivi (CAK, ADR-053 ek): alanın İÇİNDE paketlenir ve açılır, servis arşivi açmaz.

Arşivi kullanıcı kodu üretir, güvenilmez: mutlak yollu `tar` ve `find`, sabit argv, temiz ortam (`TAR_OPTIONS` yok),
`-P` yok (mutlak ve `..` yollar alan dışına çıkmaz), sahiplik ve özel izin uygulanmaz. Platformun klasörleri (`input/`,
`skills/`, `.hisar/`) arşive girmez; arşivden gelirse de (ör. `.//skills`) açılıştan sonra silinir, platform dosyaları
sonra yazılır. Yalnız dosya, klasör ve bağ taşınır (FIFO, aygıt yok). Komut çıktısı hata iletisine ve günlüğe girmez.
"""
from __future__ import annotations

import asyncio
import secrets
import shlex
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from hisar_core.errors import AppError
from modules.sandbox.domain.spec import WORKSPACE
from modules.sandbox.ports import SandboxCluster

COMMAND_S = 30                                            # tek paketleme / açma komutu
TRANSFERS, TRANSFER_WAIT_S = 4, 20                        # süreç başına eşzamanlı aktarım (bellekte en çok 25 MB)
_CLEAN = ["/usr/bin/env", "-i", "PATH=/usr/bin:/bin"]
_PLATFORM = [f"{WORKSPACE}/{name}" for name in ("input", "skills", ".hisar")]
_PRUNE = ["(", *" -o ".join(f"-path {p}" for p in _PLATFORM).split(), ")", "-prune", "-o"]
_KINDS = ["(", "-type", "f", "-o", "-type", "d", "-o", "-type", "l", ")"]


class WorkspaceArchives:
    def __init__(self, cluster: SandboxCluster, max_bytes: int) -> None:
        self._cluster, self.max_bytes = cluster, max_bytes
        self._slots = asyncio.Semaphore(TRANSFERS)

    @asynccontextmanager
    async def transfer(self) -> AsyncGenerator[None]:
        """Aktarım yeri: arşivin belleğe alındığı süre boyunca tutulur; `TRANSFER_WAIT_S` içinde açılmazsa hata."""
        try:
            async with asyncio.timeout(TRANSFER_WAIT_S):
                await self._slots.acquire()
        except TimeoutError:
            raise AppError("sandbox_unavailable", 502, "Kod çalıştırma ortamına ulaşılamadı") from None
        try:
            yield
        finally:
            self._slots.release()

    async def pack(self, namespace: str, name: str, max_bytes: int) -> bytes:
        """Alanın sıkıştırılmış arşivi; sınırı aşarsa `sandbox_file_too_large`, paketlenemezse
        `sandbox_write_failed`."""
        limit, rel = min(max_bytes, self.max_bytes), f".hisar/{secrets.token_hex(12)}"
        listed, packed = f"{WORKSPACE}/{rel}.lst", f"{WORKSPACE}/{rel}.tgz"
        await self._run(namespace, name, ["/usr/bin/mkdir", "-p", f"{WORKSPACE}/.hisar"])
        try:
            await self._run(namespace, name, ["/usr/bin/find", WORKSPACE, "-mindepth", "1", *_PRUNE, *_KINDS,
                                              "-fprintf", listed, "%P\\0"])
            # 1: arşivlenirken değişen dosya (arka planda süren süreç); arşiv geçerli
            await self._run(namespace, name, ["/usr/bin/tar", "-C", WORKSPACE, "--null", "--no-recursion", "-T", listed,
                                              "-czf", packed], ok=(0, 1))
            data = await self._cluster.read(namespace, name, f"{rel}.tgz", limit)
        finally:
            await self._cluster.run(namespace, name, _command(["/usr/bin/rm", "-f", listed, packed]), COMMAND_S)
        if data is None:
            raise _failed()
        return data

    async def unpack(self, namespace: str, name: str, data: bytes) -> None:
        """Arşiv alana açılır; var olan dosyanın üstüne yazılmaz. Bozuk, sığmayan ya da alan dışını gösteren arşiv
        `sandbox_write_failed`."""
        rel = f".hisar/{secrets.token_hex(12)}.tgz"
        await self._cluster.write(namespace, name, rel, data)
        await self._run(namespace, name, ["/usr/bin/tar", "-C", WORKSPACE, "--skip-old-files", "--no-same-owner",
                                          "--no-same-permissions", "-xzf", f"{WORKSPACE}/{rel}"])
        await self._run(namespace, name, ["/usr/bin/rm", "-rf", *_PLATFORM])
        await self._run(namespace, name, ["/usr/bin/find", WORKSPACE, "-mindepth", "1", "!", *_KINDS, "-delete"])

    async def _run(self, namespace: str, name: str, argv: list[str], ok: tuple[int, ...] = (0,)) -> None:
        code, _, _, timed_out = await self._cluster.run(namespace, name, _command(argv), COMMAND_S)
        if timed_out or code not in ok:
            raise _failed()


def _command(argv: list[str]) -> str:
    return shlex.join([*_CLEAN, *argv])


def _failed() -> AppError:
    return AppError("sandbox_write_failed", 422, "Dosya yazılamadı (alan dolu olabilir)")
