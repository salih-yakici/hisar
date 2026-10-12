"""MCP bağlantıları (docs/03 › MCP, ADR-021): saf kurallar.

Kurum karttan ya da kendi adresiyle bağlantı başvurusu yapar; sunucu LiteLLM'de **etkisiz** kurulur
(hiçbir takıma açık değil), operatör onaylar, kurum yalnızca sunucunun `readOnlyHint: true` dediği
araçları açabilir. Yazma araçları ayrı listede, yalnızca kullanıcı onayıyla çalışır (ANAYASA §7.8, ADR-040); yıkıcı
araçlar (destructiveHint) açılamaz. Kimlik bilgisi yalnızca LiteLLM'de.
"""
from __future__ import annotations

import hashlib
import ipaddress
import json
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Literal
from urllib.parse import urlsplit
from uuid import UUID

from hisar_core.errors import AppError

Hosting = Literal["kurum-ici", "bulut"]
# api_key: X-API-Key başlığı; basic: sır "kullanıcı:anahtar", LiteLLM base64'ler (Atlassian Cloud, ADR-040)
Auth = Literal["none", "bearer", "api_key", "basic", "oauth"]
Status = Literal["pending", "approved", "rejected"]
MAX_TOOLS_PER_CONNECTION = 200     # göç 0041 CHECK ile aynı; modele gideni seçim sınırlar (ADR-048)
_HOST = re.compile(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}")
# Kurum içi ağ adları: vekil zaten reddeder; burada erken ve anlaşılır hata (LiteLLM'in NO_PROXY adları dahil)
_INTERNAL_SUFFIXES = (".local", ".localhost", ".internal", ".lan", ".home", ".intranet", ".corp", ".test",
                      ".invalid", ".example", ".arpa")


@dataclass(frozen=True)
class CatalogServer:
    slug: str
    name: str
    vendor: str
    category: str
    hosting: Hosting
    data_leaves: bool
    connectable: bool
    auth: Auth
    description: str
    url: str | None = None
    dev_only: bool = False
    # Bağlantı bağlamı (ör. Atlassian site adresi): formdaki etiket, örnek ve zorunluluk
    context_label: str | None = None
    context_placeholder: str | None = None
    context_required: bool = False
    skills: tuple[str, ...] = ()          # önerilen platform skill'leri (ADR-045)


@dataclass(frozen=True)
class McpConnection:
    id: UUID
    slug: str
    name: str
    catalog_slug: str | None
    url: str
    hosting: Hosting
    status: Status
    review_note: str | None
    server_id: str | None
    server_name: str
    enabled_tools: tuple[str, ...]
    created_at: datetime
    reviewed_at: datetime | None
    write_tools: tuple[str, ...] = ()      # onaylı yazma (ADR-040)
    context: str | None = None             # asistanlara verilen bağlantı bilgisi (site, proje…)
    kind: str = "mcp"                      # mcp | api (REST API, köprü üzerinden; ADR-051)


@dataclass(frozen=True)
class McpTool:
    name: str                 # sunucudaki ad (LiteLLM öneki olmadan)
    title: str | None
    description: str
    read_only: bool           # yalnızca sunucu readOnlyHint: true dediyse
    destructive: bool = False  # sunucu destructiveHint: true dediyse (silme vb.) — hiç açılamaz
    schema_tokens: int = 0     # tanımın (açıklama + girdi şeması) modele maliyeti, yaklaşık token
    input_schema: dict | None = None   # girdi şeması (araç kataloğu, ADR-048)

    @property
    def schema_hash(self) -> str:
        """Açıklama + şema özeti: değişince katalogdaki gömme yenilenir, kayıtlı senaryo uyarılır."""
        payload = json.dumps({"d": self.description, "s": self.input_schema or {}}, sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(payload.encode()).hexdigest()[:32]


def clean_url(raw: str, dev_hosts: frozenset[str] = frozenset()) -> str:
    """https + genel ad (en az bir nokta, kurum içi son ek yok) ya da genel IP. Yol serbest; sorgu,
    kullanıcı bilgisi, parça yok. Geliştirme ana makineleri (ör. mcp-demo) düz http olabilir."""
    value = raw.strip()
    parts = urlsplit(value)
    host = (parts.hostname or "").lower()
    try:
        port = parts.port
    except ValueError:
        raise AppError("validation_error", 422, "Geçersiz port") from None
    if parts.username or parts.password or parts.query or parts.fragment or not host or len(value) > 300:
        raise AppError("validation_error", 422,
                       "Adres https://alan/yol biçiminde olmalı (sorgu ve kullanıcı bilgisi yok)")
    if host in dev_hosts and parts.scheme in ("http", "https"):
        return value
    if parts.scheme != "https":
        raise AppError("validation_error", 422, "Adres https olmalı")
    try:
        ip = ipaddress.ip_address(host.strip("[]"))
    except ValueError:
        ip = None
    if ip is not None:
        if not ip.is_global:
            raise AppError("mcp_url_not_public", 422, "Adres genel internetten erişilebilir olmalı (iç adres değil)")
    elif not _HOST.fullmatch(host) or host.endswith(_INTERNAL_SUFFIXES):
        raise AppError("mcp_url_not_public", 422, "Adres genel bir alan adı olmalı (ör. mcp.firma.com.tr)")
    if port is not None and port not in (443, 8443):
        raise AppError("validation_error", 422, "Port 443 ya da 8443 olmalı")
    return value


def check_resolved(addresses: list[str]) -> None:
    """Adın çözüldüğü adreslerin hepsi genel olmalı (erken, anlaşılır hata; asıl engel çıkış vekilinde)."""
    if not addresses:
        raise AppError("mcp_url_unresolvable", 422, "Alan adı çözülemedi")
    if any(not ipaddress.ip_address(a).is_global for a in addresses):
        raise AppError("mcp_url_not_public", 422, "Alan adı iç bir adrese çözülüyor; genel adres gerekli")


CONTEXT_MAX = 1000


def clean_context(raw: str | None) -> str | None:
    """Bağlantı bağlamı: boşluklar toparlanır, ≤ 1000 karakter; boşsa None."""
    value = "\n".join(" ".join(line.split()) for line in (raw or "").strip().splitlines()).strip()
    if len(value) > CONTEXT_MAX:
        raise AppError("validation_error", 422, f"Bağlam en fazla {CONTEXT_MAX} karakter")
    return value or None


def server_name(tenant_id: UUID, slug: str) -> str:
    """LiteLLM'de benzersiz ad; araçlar `<ad>-<araç>` önekini alır. LiteLLM adda `-` kabul etmez (ayraç)."""
    return f"h{tenant_id.hex[:10]}_{slug.replace('-', '_')}"


def check_tools(selected: list[str], available: list[McpTool],
                write: list[str] | None = None) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Açılacak araçlar sunucuda olmalı. Okuma listesi yalnızca salt okunur araçlar (ANAYASA §7.8); yazma listesi
    (ADR-040) yalnızca salt okunur olmayan ve yıkıcı olmayan araçlar — onların her çağrısı kullanıcı onayı ister."""
    by_name = {t.name: t for t in available}
    chosen = tuple(dict.fromkeys(selected))
    writes = tuple(dict.fromkeys(write or []))
    if len(chosen) + len(writes) > MAX_TOOLS_PER_CONNECTION:
        raise AppError("validation_error", 422, f"Bağlantı başına en fazla {MAX_TOOLS_PER_CONNECTION} araç")
    unknown = [t for t in (*chosen, *writes) if t not in by_name]
    if unknown:
        raise AppError("validation_error", 422, f"Sunucuda olmayan araç: {', '.join(unknown)}")
    not_read = [t for t in chosen if not by_name[t].read_only]
    if not_read:
        raise AppError("mcp_write_tool_blocked", 422,
                       f"Yazma yapabilen araç okuma listesinde açılamaz; onaylı yazma olarak aç: {', '.join(not_read)}")
    destructive = [t for t in writes if by_name[t].destructive]
    if destructive:
        raise AppError("mcp_destructive_tool_blocked", 422,
                       f"Silme gibi geri alınamaz işlem yapan araç açılamaz: {', '.join(destructive)}")
    read_in_write = [t for t in writes if by_name[t].read_only]
    if read_in_write:
        raise AppError("validation_error", 422, f"Salt okunur araç okuma listesinde açılır: {', '.join(read_in_write)}")
    return chosen, writes


def team_permissions(connections: list[McpConnection]) -> dict[str, list[str]]:
    """Kiracı takımının LiteLLM izni: yalnızca onaylı ve en az bir aracı açık bağlantılar. Boş araç listesi
    LiteLLM'de "hepsi" anlamına gelebilir; bu yüzden aracı açık olmayan sunucu hiç verilmez. Yazma araçları da
    izinde (ajan çalıştırabilsin); onaysız çalışmamaları agent-service'in kapısında (ADR-040) — LiteLLM'in /mcp
    ucu dışarı açık değil, düz model geçişi MCP araç türünü reddeder."""
    return {c.server_id: [*c.enabled_tools, *c.write_tools] for c in connections
            if c.status == "approved" and c.server_id and (c.enabled_tools or c.write_tools)}


def auto_approvable(card: CatalogServer | None) -> bool:
    """Operatör onayı yalnızca riskli bağlantılara (karar 2026-10-06, ADR-021 eki): katalog dışı tamamen özel
    adresler ve bulut sunucuları (veri dışarı çıkar). Katalogdaki kurum içi sunucu (kurumun kendi veri merkezi)
    onaysız açılır; iç adres koruması (çıkış vekili + adres denetimi) her durumda geçerli."""
    return card is not None and card.hosting == "kurum-ici" and not card.data_leaves
