"""MCP bağlantıları (docs/03 › MCP, ADR-021): saf kurallar. Tipler sözleşmede; dış adres güvenliği `hisar_core.urls`.

Kurum karttan ya da kendi adresiyle bağlantı başvurusu yapar; sunucu LiteLLM'de **etkisiz** kurulur (hiçbir takıma
açık değil), operatör onaylar, kurum yalnızca sunucunun `readOnlyHint: true` dediği araçları açabilir. Yazma araçları
ayrı listede, yalnızca kullanıcı onayıyla çalışır (ANAYASA §7.8, ADR-040); yıkıcı araçlar açılamaz.
"""
from __future__ import annotations

import json
import re
from collections.abc import Sequence
from typing import Any
from uuid import UUID, uuid5

from hisar_core.errors import AppError
from hisar_core.text import clean_text, slugify
from modules.connections.contract import (
    TOOL_OVERHEAD_TOKENS,
    CatalogServer,
    ConnectionStatus,
    McpConnection,
    McpTool,
)

MAX_TOOLS_PER_CONNECTION = 200     # göç 0041 CHECK ile aynı; modele gideni seçim sınırlar (ADR-048)
CONNECTION_NAME_MIN, CONNECTION_SLUG_MIN = 2, 3     # bağlantı adı ve kısa adı (MCP ve REST bağlantısı)


def connection_slug(name: str) -> str:
    """Bağlantının kısa adı: addan, en çok 32 karakter; çok kısaysa önekli."""
    slug = slugify(name)[:32].strip("-")
    return slug if len(slug) >= CONNECTION_SLUG_MIN else f"baglanti-{slug}".strip("-")


CONTEXT_MAX = 1000
SCHEMA_CHARS_PER_TOKEN = 3    # araç şeması boyutu tahmini: karakter / token


def schema_tokens(input_schema: dict[str, Any] | None, description: str) -> int:
    """Asistanın her istekte modele gönderdiği araç tanımının yaklaşık boyutu."""
    return len(json.dumps(input_schema or {}, ensure_ascii=False) + description) // SCHEMA_CHARS_PER_TOKEN \
        + TOOL_OVERHEAD_TOKENS


def clean_context(raw: str | None) -> str | None:
    """Bağlantı bağlamı: boşluklar toparlanır, ≤ 1000 karakter; boşsa None."""
    return clean_text(raw, CONTEXT_MAX, "Bağlam", multiline=True) or None


def server_name(tenant_id: UUID, slug: str) -> str:
    """LiteLLM'de benzersiz ad; araçlar `<ad>-<araç>` önekini alır. LiteLLM adda `-` kabul etmez (ayraç)."""
    return f"h{tenant_id.hex[:10]}_{slug.replace('-', '_')}"


def user_server_id(connection_id: UUID) -> str:
    """Karma kipte kullanıcı kimlikli ikinci LiteLLM sunucusunun kimliği: bağlantı kimliğinden deterministik (UUIDv5).
    Birinci sunucunun kimliği bağlantı kimliğinin kendisi; yeniden denemede aynı kimlikler (DZ3 A3)."""
    return str(uuid5(connection_id, "user-server"))


def check_tools(selected: Sequence[str], available: list[McpTool],
                write: Sequence[str] | None = None) -> tuple[tuple[str, ...], tuple[str, ...]]:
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
    out: dict[str, list[str]] = {}
    for c in connections:
        if c.status != ConnectionStatus.APPROVED or not c.server_id:
            continue
        if c.second_server() and c.user_server_id:      # ADR-072: okuma kurum, yazma kullanıcı kimliği
            grants = [(c.server_id, list(c.enabled_tools)), (c.user_server_id, list(c.write_tools))]
        else:
            grants = [(c.server_id, [*c.enabled_tools, *c.write_tools])]
        out.update((server, tools) for server, tools in grants if tools)
    return out


def auto_approvable(card: CatalogServer | None) -> bool:
    """Operatör onayı yalnızca riskli bağlantılara (karar 2026-10-06, ADR-021 eki): katalog dışı tamamen özel
    adresler ve bulut sunucuları (veri dışarı çıkar). Katalogdaki kurum içi sunucu (kurumun kendi veri merkezi)
    onaysız açılır; iç adres koruması (çıkış vekili + adres denetimi) her durumda geçerli."""
    return card is not None and card.hosting == "on-prem" and not card.data_leaves


AUTHS = ("none", "bearer", "api_key", "basic")


def clean_secret(auth: str, secret: str | None) -> str | None:
    """Yapıştırırken gelen boşluk ve satır sonu atılır (Atlassian anahtarında 401 sebebiydi); basic'te iki parça
    ayrı ayrı kırpılır."""
    if secret is None:
        return None
    if auth == "basic" and ":" in secret:
        user, _, key = secret.partition(":")
        return f"{user.strip()}:{key.strip()}"
    return secret.strip()


def check_credentials(auth: str, secret: str | None) -> None:
    """Kurum kimliğinin türü ve belirteci (bağlantı açarken)."""
    if auth not in AUTHS:
        raise AppError("validation_error", 422, "Kimlik doğrulama: none, bearer, api_key ya da basic")
    if auth != "none" and not (secret or "").strip():
        raise AppError("validation_error", 422, "Belirteç gerekli")
    if auth == "basic" and not re.fullmatch(r"[^:\s]+:\S+", secret or ""):
        raise AppError("validation_error", 422, "Kullanıcı adı (e-posta) ve API anahtarı gerekli")


def connection_name(raw: str) -> tuple[str, str]:
    """Görünen ad (boşluklar sadeleşir, en çok 60) ve kısa adı; çok kısaysa 422."""
    name = " ".join(raw.split())[:60]
    slug = connection_slug(name)
    if len(name) < CONNECTION_NAME_MIN or len(slug) < CONNECTION_SLUG_MIN:
        raise AppError("validation_error", 422, "Ad en az 3 harf ya da rakam içermeli")
    return name, slug
