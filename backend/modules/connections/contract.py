"""connections sözleşmesi (ANAYASA §2, B2; HS): bağlantılar, araç kataloğu, kurum kuralları.

Okuma sözleşmesi `ToolCatalog`: harness'in bağlantıları, araçları ve kurum kurallarını okuduğu tek yol (HS 4a).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from hisar_core.tool_rules import ToolRule

# Bağlı sistemin araç çıktısından modele giden en çok metin (karakter). MCP istemcisi (harness) ve REST köprüsü
# (api-bridge) aynı sınırı uygular.
TOOL_OUTPUT_LIMIT = 8000


# --- Okuma sözleşmesi: harness'in araç kataloğu ve kurum kuralları (HS adım 4a) ----------------------------------


@dataclass(frozen=True)
class McpServer:
    """Kiracının onaylı MCP bağlantısı (göç 0014): asistan tanımındaki kısa ad → LiteLLM sunucu adı."""
    slug: str
    name: str
    server_name: str
    write_tools: tuple[str, ...] = ()     # kurumun onaylı yazma için açtığı araçlar (ADR-040)
    context: str | None = None            # kurumun bağlantı bilgisi (site, varsayılan proje…), talimata eklenir
    catalog_slug: str | None = None       # katalog kartı: araç sonucu ipuçları

@dataclass(frozen=True)
class CatalogTool:
    """Araç kataloğundan (ADR-048) bir araç: kurumca açılmış (okuma ya da onaylı yazma)."""
    connection: str           # bağlantı kısa adı
    name: str                 # sunucudaki ad (önek yok)
    description: str
    input_schema: dict
    embedded: bool = True     # gömmesi var mı (yoksa sıralanamaz, yine verilir)

class ToolCatalog(Protocol):
    async def approved(self, tenant_id: UUID, slugs: tuple[str, ...]) -> list[McpServer]: ...

    async def tools(self, tenant_id: UUID, slugs: tuple[str, ...]) -> list[CatalogTool]:
        """Asistanın bağlantılarında kurumca açılmış araçlar (onaylı bağlantı; okuma + yazma listesi)."""
        ...

    async def rank(self, tenant_id: UUID, slugs: tuple[str, ...], vector: list[float],
                   limit: int) -> list[tuple[str, str, float]]:
        """Kosinüs benzerliğine göre (bağlantı, araç, benzerlik 0–1), yalnızca açılmış ve gömülü araçlar."""
        ...

    async def rules(self, tenant_id: UUID, slugs: tuple[str, ...]) -> list[ToolRule]:
        """Kurumun araç kuralları (ADR-049), yalnızca bu bağlantılarınkiler, sırayla."""
        ...

    async def record_rule(self, tenant_id: UUID, rule_id: UUID, tool: str, effect: str) -> None:
        """Denetim kaydı `tool_rule.applied` (argüman yok, ANAYASA §7.7)."""
        ...
