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
from collections.abc import AsyncGenerator, Awaitable, Callable
from contextlib import AsyncExitStack, asynccontextmanager
from weakref import WeakValueDictionary

from hisar_core.errors import AppError
from modules.sandbox.domain.spec import UNAVAILABLE, WORKSPACE
from modules.sandbox.ports import SandboxCluster

COMMAND_S = 30                                            # tek paketleme / açma komutu
TRANSFERS, TRANSFER_WAIT_S = 4, 20                        # süreç başına eşzamanlı aktarım (bellekte en çok 25 MB)
TENANT_TRANSFERS = 2                                      # bir kurumun payı
TRANSFER_S = 60                                           # paketleme ya da açmanın tamamı (yer beklemesi dahil)
_CLEAN = ["/usr/bin/env", "-i", "PATH=/usr/bin:/bin"]
_PLATFORM = [f"{WORKSPACE}/{name}" for name in ("input", "skills", ".hisar")]
_PRUNE = ["(", *" -o ".join(f"-path {p}" for p in _PLATFORM).split(), ")", "-prune", "-o"]
_KINDS = ["(", "-type", "f", "-o", "-type", "d", "-o", "-type", "l", ")"]


class WorkspaceArchives:
    def __init__(self, cluster: SandboxCluster, max_bytes: int) -> None:
        self._cluster, self.max_bytes = cluster, max_bytes
        self._slots = asyncio.Semaphore(TRANSFERS)
        self._shares: WeakValueDictionary[str, asyncio.Semaphore] = WeakValueDictionary()    # süren aktarımı olan kurum

    @asynccontextmanager
    async def transfer(self, namespace: str) -> AsyncGenerator[None]:
        """Aktarım yeri: arşiv yalnız bu sürede bellektedir. Okumayı alan yavaşlatabilir; kurumun payı sınırlı olduğu
        için öteki kurumların yeri dolmaz. `TRANSFER_WAIT_S` içinde yer açılmazsa hata."""
        share = self._shares.setdefault(namespace, asyncio.Semaphore(TENANT_TRANSFERS))
        async with AsyncExitStack() as held:
            try:
                async with asyncio.timeout(TRANSFER_WAIT_S):
                    await held.enter_async_context(share)
                    await held.enter_async_context(self._slots)
            except TimeoutError:
                raise AppError(*UNAVAILABLE) from None
            yield

    async def pack(self, namespace: str, name: str, max_bytes: int) -> bytes:
        """Alanın sıkıştırılmış arşivi; sınırı aşarsa `sandbox_file_too_large`, paketlenemezse
        `sandbox_write_failed`, `TRANSFER_S` içinde bitmezse `sandbox_unavailable`."""
        limit, rel = min(max_bytes, self.max_bytes), f".hisar/{secrets.token_hex(12)}"
        listed, packed = f"{WORKSPACE}/{rel}.lst", f"{WORKSPACE}/{rel}.tgz"
        async with _bounded(), AsyncExitStack() as held:
            await self._run(namespace, name, ["/usr/bin/mkdir", "-p", f"{WORKSPACE}/.hisar"])
            try:
                await self._run(namespace, name, ["/usr/bin/find", WORKSPACE, "-mindepth", "1", *_PRUNE, *_KINDS,
                                                  "-fprintf", listed, "%P\\0"])
                # 1: arşivlenirken değişen dosya (arka planda süren süreç); arşiv geçerli
                await self._run(namespace, name, ["/usr/bin/tar", "-C", WORKSPACE, "--null", "--no-recursion", "-T",
                                                  listed, "-czf", packed], ok=(0, 1))
                await held.enter_async_context(self.transfer(namespace))       # silme bitene kadar: veri bellekte
                data = await self._cluster.read(namespace, name, f"{rel}.tgz", limit)
            except AppError:
                await self._remove(namespace, name, listed, packed)
                raise
            await self._remove(namespace, name, listed, packed)
        if data is None:
            raise _failed()
        return data

    async def unpack(self, namespace: str, name: str, receive: Callable[[], Awaitable[bytes]]) -> None:
        """Arşiv alana açılır; var olan dosyanın üstüne yazılmaz. `receive` gövdeyi okur, yer alınınca çağrılır. Bozuk,
        sığmayan ya da alan dışını gösteren arşiv `sandbox_write_failed`, süre dolarsa `sandbox_unavailable`."""
        rel = f".hisar/{secrets.token_hex(12)}.tgz"
        async with _bounded():
            async with self.transfer(namespace):
                await self._cluster.write(namespace, name, rel, await receive())
            await self._run(namespace, name, ["/usr/bin/tar", "-C", WORKSPACE, "--skip-old-files", "--no-same-owner",
                                              "--no-same-permissions", "-xzf", f"{WORKSPACE}/{rel}"])
            await self._run(namespace, name, ["/usr/bin/rm", "-rf", *_PLATFORM])
            await self._run(namespace, name, ["/usr/bin/find", WORKSPACE, "-mindepth", "1", "!", *_KINDS, "-delete"])

    async def _remove(self, namespace: str, name: str, *paths: str) -> None:
        await self._cluster.run(namespace, name, _command(["/usr/bin/rm", "-f", *paths]), COMMAND_S)

    async def _run(self, namespace: str, name: str, argv: list[str], ok: tuple[int, ...] = (0,)) -> None:
        code, _, _, timed_out = await self._cluster.run(namespace, name, _command(argv), COMMAND_S)
        if timed_out or code not in ok:
            raise _failed()


@asynccontextmanager
async def _bounded() -> AsyncGenerator[None]:
    """Aktarımın tek üst süresi. Dolunca alandaki geçici dosya silinmez: o alan artık kullanılmaz, kapanır."""
    try:
        async with asyncio.timeout(TRANSFER_S):
            yield
    except TimeoutError:
        raise AppError(*UNAVAILABLE) from None


def _command(argv: list[str]) -> str:
    return shlex.join([*_CLEAN, *argv])


def _failed() -> AppError:
    return AppError("sandbox_write_failed", 422, "Dosya yazılamadı (alan dolu olabilir)")
