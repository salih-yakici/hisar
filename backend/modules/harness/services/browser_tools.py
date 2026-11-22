"""Tarayıcı araçları (TA, ADR-078): Playwright MCP, kurumun alanındaki tarayıcılı sandbox oturumunda.

Oturum ilk tarayıcı aracında açılır (kod araçlarının deseni), koşu sonunda kapanır. Yazan araçlar burada değil,
`WriteGate`'te onaya düşer (Toolbox bunları yazma bağlaması olarak bildirir); burada izin listesi, adım sınırı ve
sonucun kısaltılması. Sayfa içeriği modele gider, loga gitmez (§7.7).
"""
from __future__ import annotations

import asyncio
import hashlib
import logging
import re
from uuid import UUID

from hisar_core.errors import AppError
from modules.harness.domain.browser import CONNECTION, SCHEMAS, WRITE
from modules.harness.ports import BrowserMcp, Sandbox

log = logging.getLogger("hisar.agent")
# İşlem sonrası sayfa ağacını Playwright MCP dosyaya yazıp bağlantı verir (yalnızca açık browser_snapshot satır içi);
# dosya modelin erişemediği bir yerde, adı ref sanılıyor (yerel modelle e2e'de görüldü): yerine yönerge
_SNAPSHOT_FILE = re.compile(r"^- \[Snapshot\]\([^)]*\)$", re.M)
SNAPSHOT_NEXT = "(Öğeleri ve ref'lerini görmek için şimdi browser_snapshot çağır; dosya adı ref değildir.)"


class BrowserToolError(Exception):
    """Modele "araç başarısız" olarak döner; döngü sürer."""


class ScopedBrowser:
    """Aynı tarayıcı oturumunun kapsamlı görünümü (AM3). Yazan araçlar `write` ise görünür."""

    def __init__(self, browser: BrowserTools, write: bool) -> None:  # noqa: FBT001 DZ2 taban (ADR-094)
        self._browser, self._write = browser, write

    def tools(self) -> dict[str, dict]:
        return {n: s for n, s in self._browser.tools().items() if self._write or n not in WRITE}

    def schemas(self) -> list[dict]:
        names = self.tools()
        return [s for s in self._browser.schemas() if s["function"]["name"] in names]

    async def run(self, name: str, args: dict) -> str:
        if name not in self.tools():
            raise BrowserToolError(f"Bu kapsamda yok: {name}")
        return await self._browser.run(name, args)


class BrowserTools:
    def __init__(self, sandbox: Sandbox, mcp: BrowserMcp, tenant_id: UUID, limits: dict[str, int],
                 concurrency: int, domains: tuple[str, ...], result_chars: int, steps_max: int,
                 write: bool = True) -> None:  # noqa: FBT001, FBT002 DZ2 taban (ADR-094)
        """`write`: bu çalıştırmada yazma mümkün mü (kanal / kademe); değilse yazan araçlar verilmez."""
        self._sandbox, self._mcp, self._tenant = sandbox, mcp, tenant_id
        self._limits, self._concurrency, self._domains = limits, concurrency, domains
        self._chars, self._steps_max = result_chars, steps_max
        self._tools = {n: s for n, s in SCHEMAS.items() if write or n not in WRITE}
        self._session: str | None = None
        self._endpoint: tuple[str, dict[str, str]] | None = None
        self.steps = 0
        self._serial = asyncio.Lock()    # paralel alt görevler tek sayfayı bozmasın (AM3)
        self.key: str | None = None      # konuşmaya bağlı tarayıcı (koşunun thread'i); yoksa koşu başına

    def tools(self) -> dict[str, dict]:
        """Bu çalıştırmada verilen araçlar: ad → şema (açıklama, parametreler)."""
        return dict(self._tools)

    def schemas(self) -> list[dict]:
        return [{"type": "function", "function": {"name": n, "description": f"[{CONNECTION}] {s['description']}",
                                                  "parameters": s["parameters"]}} for n, s in self._tools.items()]

    async def run(self, name: str, args: dict) -> str:
        if name not in self._tools:
            raise BrowserToolError(f"Bilinmeyen tarayıcı aracı: {name}")
        if self.steps >= self._steps_max:
            raise BrowserToolError(f"Bu koşuda tarayıcı adım sınırı doldu ({self._steps_max}); bulduklarınla cevap ver")
        self.steps += 1
        async with self._serial:
            url, headers = await self._ensure()
            try:
                text, failed = await self._mcp.call(url, headers, name, args)
            except AppError as exc:
                raise BrowserToolError(exc.message) from None
        if failed:
            raise BrowserToolError(text[:500] or "Tarayıcı işlemi başarısız")
        text = _SNAPSHOT_FILE.sub(SNAPSHOT_NEXT, text)
        if len(text) > self._chars:
            text = text[:self._chars] + "\n(kısaltıldı: sayfa uzun; browser_snapshot'a target vererek bir bölümü iste)"
        return text or "Sonuç boş."

    def scoped(self, write: bool) -> ScopedBrowser:  # noqa: FBT001 DZ2 taban (ADR-094)
        """Alt görevin ya da orkestratörün görünümü (AM3): aynı oturum, araçlar kapsama göre."""
        return ScopedBrowser(self, write)

    def bind(self, thread: str | None) -> None:
        """Koşunun thread'i: onayla duran koşu sürdüğünde aynı tarayıcıya (aynı sayfa, doldurulmuş form) dönülür."""
        self.key = hashlib.sha256(f"{self._tenant}:{thread}".encode()).hexdigest()[:24] if thread else None

    async def _ensure(self) -> tuple[str, dict[str, str]]:
        if self._endpoint is not None:     # başlıklar her çağrıda taze (iş belirteci kısa ömürlü; SG F2)
            return await self._sandbox.browser_endpoint(self._tenant, self._session)
        try:
            opened = await self._sandbox.open(self._tenant, self._limits, self._concurrency, self._domains,
                                              browser=True, key=self.key)
        except AppError as exc:
            raise BrowserToolError(exc.message) from None
        self._session = opened.id
        url, headers = await self._sandbox.browser_endpoint(self._tenant, opened.id)
        if not opened.resumed:
            try:
                await self._mcp.start(url, headers)
            except AppError as exc:
                await self.finish()
                raise BrowserToolError(exc.message) from None
        self._endpoint = url, headers
        log.info("agent.browser_opened", extra={"domains": len(self._domains), "resumed": opened.resumed})
        return self._endpoint

    async def finish(self, keep: bool = False) -> None:  # noqa: FBT001, FBT002 DZ2 taban (ADR-094)
        """Koşu bitince oturum kapanır (pod silinir; tarayıcı durumu gider). `keep`: koşu onayda durdu — konuşmaya
        bağlı tarayıcı süresi (sandbox oturum ömrü) dolana kadar açık kalır, karar gelince aynı sayfadan sürer."""
        if self._session is not None and not (keep and self.key):
            await self._sandbox.close(self._tenant, self._session)
            log.info("agent.browser_closed", extra={"steps": self.steps})
        self._session, self._endpoint = None, None
