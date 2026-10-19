"""connections sözleşmesi (ANAYASA §2, B2; HS): bağlantılar, araç kataloğu, kurum kuralları.

Okuma sözleşmesi `ToolCatalog`: harness'in bağlantıları, araçları ve kurum kurallarını okuduğu tek yol (HS 4a).

M3: kurum kurallarının biçimi + değerlendirmesi (ADR-049; harness çalışma anında) burada, saf; argüman örüntüleri
evaluation sözleşmesinde (ADR-047). Kural doğrulaması modülün domain'inde.
"""
from __future__ import annotations

import hashlib
import json
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal, Protocol
from uuid import UUID

from hisar_core.jobs import Job
from modules.evaluation.contract import pattern_matches, pattern_text  # argüman örüntüleri evaluation'da (ADR-047)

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
    identity_mode: str = "tenant"         # tenant | user | mixed (ADR-072)
    user_server_name: str | None = None   # karma kipte yazma araçlarının sunucusu (kullanıcı kimliği)

    def server_for(self, write: bool) -> str:
        """Aracın çağrıldığı LiteLLM sunucusu: karma kipte yazma kullanıcı kimliğiyle ikinci sunucudan."""
        return self.user_server_name if write and self.user_server_name else self.server_name

    def per_user(self, write: bool) -> bool:
        """Çağrı kullanıcının kendi belirteciyle mi (bağlı değilse "hesabını bağla")."""
        return self.identity_mode == "user" or (self.identity_mode == "mixed" and write)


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


# --- Araç kataloğu (ADR-048): gömülen araç metni — katalog gömmesi ve ölçüm (evals/tools) aynı biçimi kullanır ---


def tool_text(connection: str, title: str, description: str, context: str | None = None) -> str:
    """Aracın gömülen metni: bağlantı adı (+ kurumun bağlantı bilgisi: site, proje anahtarları) + başlık + açıklama.
    Bağlantı bilgisi soruyla sistemi eşler (ör. "SCRUM'daki hatalar" → Jira); ölçüm evals/tools."""
    where = f"{connection} ({' '.join(context.split())[:300]})" if context else connection
    return f"{where} · {title}: {description}"[:2000]


# --- Kurum kuralları (ADR-049): biçim ve değerlendirme ------------------------------------------------------------
# Kural = araç (ya da bağlantının bütün araçları) + koşullar (hepsi sağlanmalı) + sonuç. Sıraya göre ilk eşleşen karar
# verir: `allow` istisnadır, `approve` onay ister (yalnızca yazma aracında), `deny` engeller. Kurallar izin katmanının
# kararını yalnızca daraltır.

OPS = ("eq", "neq", "contains", "not_contains", "starts_with", "in", "not_in", "lte", "gte", "exists", "missing",
       "matches")
EFFECTS = ("allow", "approve", "deny")
CHANNELS = ("portal", "api", "embed", "preview", "eval")
ALL_TOOLS = "*"
CONDITIONS_MAX = 10
NAME_MAX, MESSAGE_MAX, FIELD_MAX, VALUE_MAX, LIST_MAX = 80, 300, 120, 200, 50
_MISSING = object()


@dataclass(frozen=True)
class Condition:
    field: str                 # iç içe yol: fields.project.key
    op: str
    value: str | list[str] | None = None


@dataclass(frozen=True)
class ToolRule:
    id: UUID | None
    name: str
    connection: str            # bağlantı kısa adı
    tool: str                  # araç adı ya da "*"
    conditions: tuple[Condition, ...]
    effect: str
    message: str = ""
    assistants: tuple[str, ...] = ()     # asistan kısa adları; boş = hepsi
    channels: tuple[str, ...] = ()       # boş = hepsi
    enabled: bool = True
    position: int = 0


@dataclass(frozen=True)
class Verdict:
    rule: ToolRule | None
    effect: str | None         # None: hiçbir kural eşleşmedi
    warnings: tuple[str, ...] = field(default_factory=tuple)


def _norm(value: object) -> str:
    text = value if isinstance(value, str) else pattern_text(value)
    return " ".join(unicodedata.normalize("NFC", text).replace("İ", "i").replace("I", "ı").lower().split())


def _number(value: object) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int | float):
        return float(value)
    try:
        return float(str(value).replace(",", "."))
    except ValueError:
        return None


def _lookup(arguments: dict, path: str) -> object:
    current: object = arguments
    for part in path.split("."):
        if isinstance(current, dict) and part in current:
            current = current[part]
        elif isinstance(current, list) and part.isdigit() and int(part) < len(current):
            current = current[int(part)]
        else:
            return _MISSING
    return current


def condition_holds(c: Condition, arguments: dict) -> bool:
    value = _lookup(arguments, c.field)
    if c.op == "exists":
        return value is not _MISSING and value not in (None, "", [], {})
    if c.op == "missing":
        return value is _MISSING or value in (None, "", [], {})
    if value is _MISSING:
        return c.op in ("neq", "not_contains", "not_in")          # olmayan alan "eşit değil"
    match c.op:
        case "eq":
            return _norm(value) == _norm(c.value)
        case "neq":
            return _norm(value) != _norm(c.value)
        case "contains":
            return _norm(c.value) in _norm(value)
        case "not_contains":
            return _norm(c.value) not in _norm(value)
        case "starts_with":
            return _norm(value).startswith(_norm(c.value))
        case "in":
            return _norm(value) in {_norm(v) for v in c.value or ()}
        case "not_in":
            return _norm(value) not in {_norm(v) for v in c.value or ()}
        case "lte" | "gte":
            left, right = _number(value), _number(c.value)
            if left is None or right is None:
                return False
            return left <= right if c.op == "lte" else left >= right
        case "matches":
            return pattern_matches("re:" + str(c.value), value)
    return False


def applies(rule: ToolRule, connection: str, tool: str, assistant: str, channel: str) -> bool:
    return (rule.enabled and rule.connection == connection and rule.tool in (ALL_TOOLS, tool)
            and (not rule.assistants or assistant in rule.assistants)
            and (not rule.channels or channel in rule.channels))


def evaluate(rules: list[ToolRule] | tuple[ToolRule, ...], connection: str, tool: str, arguments: dict,
             assistant: str, channel: str, write: bool) -> Verdict:
    """Sıraya göre ilk eşleşen kural. Okuma aracında `approve` (onay akışı yok) `deny` sayılmaz, atlanır."""
    for rule in sorted(rules, key=lambda r: r.position):
        if not applies(rule, connection, tool, assistant, channel):
            continue
        if rule.effect == "approve" and not write:
            continue
        if all(condition_holds(c, arguments) for c in rule.conditions):
            return Verdict(rule, rule.effect)
    return Verdict(None, None)


# --- Bağlantılar (ADR-021 MCP, ADR-051 REST API): portal ve ops-api router'larının kullandığı tipler ve servisler ---

Hosting = Literal["kurum-ici", "bulut"]
# api_key: X-API-Key başlığı; basic: sır "kullanıcı:anahtar", LiteLLM base64'ler (Atlassian Cloud, ADR-040)
Auth = Literal["none", "bearer", "api_key", "basic", "oauth"]
Status = Literal["pending", "approved", "rejected"]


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
    identity_mode: str = "tenant"          # tenant | user | mixed (ADR-072)
    user_server_id: str | None = None      # karma kipte kullanıcı kimlikli ikinci sunucu
    user_server_name: str | None = None
    catalog_subject: str | None = None     # araç listesini kendi hesabıyla okuyan yönetici (kullanıcı / karma kip)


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


@dataclass(frozen=True)
class ApiSource:
    kind: str                            # openapi | manual
    spec_text: str | None = None
    spec_url: str | None = None
    manual: tuple[dict, ...] = ()


@dataclass(frozen=True)
class ApiDetail:
    connection: McpConnection
    auth: str
    auth_name: str | None
    source: str
    spec_title: str | None
    spec_version: str | None
    operations: list[Any]                # domain/api_tools.Operation


@dataclass(frozen=True)
class SavedRule:
    rule: ToolRule
    warnings: tuple[str, ...]


# --- LiteLLM takım izni (M3 adım 5): bağlantı değişikliğiyle aynı transaction'da kuyruğa, portal-api'nin DBOS işçisi
# kurumun güncel onaylı bağlantılarından izni yazar (idempotent; kurum başına sıralı, yanıt yoksa yeniden dener).
TEAM_SYNC_APP, TEAM_SYNC_QUEUE, TEAM_SYNC_WORKFLOW = "hisar-portal", "connections", "connections.sync_team"


def team_sync_job(tenant_id: UUID, change_id: str) -> Job:
    """`change_id`: değişikliğin kimliği (her değişiklik ayrı iş; hepsi o anki güncel durumu yazar)."""
    return Job(TEAM_SYNC_APP, TEAM_SYNC_QUEUE, TEAM_SYNC_WORKFLOW, f"team-sync:{tenant_id}:{change_id}", (tenant_id,),
               partition=str(tenant_id))


# (açık transaction, kiracı) → ConnectionsTables (.mcp, .api_connections, .tool_rules). SQL modülün adaptörlerinde.
ConnectionsTablesFor = Callable[[Any, UUID], Any]


class McpConnections(Protocol):
    """MCP bağlantıları (ADR-021): başvuru, araç açma, kimlik, operatör onayı. `approved`: dört göz isteği."""

    def catalog(self) -> list[CatalogServer]: ...

    async def list(self, actor: Any) -> list[McpConnection]: ...

    async def connect(self, actor: Any, *, name: str, catalog_slug: str | None, url: str | None, auth: str,
                      secret: str | None, user_id: UUID | None, context: str | None = None) -> McpConnection: ...

    async def tools(self, actor: Any, connection_id: UUID) -> tuple[McpConnection, list[McpTool]]: ...

    async def set_tools(self, actor: Any, connection_id: UUID, tools: list[str], write_tools: list[str] | None = None,
                        approved: Any = None) -> McpConnection: ...

    async def set_context(self, actor: Any, connection_id: UUID, context: str | None) -> McpConnection: ...

    async def update_credentials(self, actor: Any, connection_id: UUID, auth: str | None,
                                 secret: str | None) -> McpConnection: ...

    async def refresh_catalog(self, tenant_id: UUID) -> tuple[int, int]: ...

    async def delete(self, actor: Any, connection_id: UUID) -> None: ...

    async def review(self, tenant_id: UUID, connection_id: UUID, approve: bool, actor: str,
                     note: str | None = None) -> McpConnection: ...


class ApiConnections(Protocol):
    """REST API bağlantıları (ADR-051): önizleme, bağlama, ayrıntı, kimlik, işlem deneme."""

    async def preview(self, actor: Any, source: ApiSource) -> Any: ...    # domain/api_tools.ParseResult

    async def connect(self, actor: Any, *, name: str, base_url: str, auth: str, auth_name: str | None,
                      secret: str | None, source: ApiSource, selected: list[str] | None, kinds: dict[str, str],
                      context: str | None, user_id: UUID | None) -> McpConnection: ...

    async def detail(self, actor: Any, connection_id: UUID) -> ApiDetail: ...

    async def update_credentials(self, actor: Any, connection_id: UUID, auth: str, auth_name: str | None,
                                 secret: str | None) -> McpConnection: ...

    async def try_operation(self, actor: Any, connection_id: UUID, name: str, arguments: dict) -> tuple[str, bool]: ...


class ToolRules(Protocol):
    """Kurum kuralları (ADR-049); değişiklik dört gözdeyse istek oluşur, `apply_change` onaylananı uygular."""

    async def list(self, actor: Any) -> list[ToolRule]: ...

    async def create(self, actor: Any, rule: ToolRule, approved: Any = None) -> SavedRule: ...

    async def update(self, actor: Any, rule_id: UUID, rule: ToolRule, approved: Any = None) -> SavedRule: ...

    async def delete(self, actor: Any, rule_id: UUID, approved: Any = None) -> None: ...

    async def reorder(self, actor: Any, ids: list[UUID], approved: Any = None) -> list[ToolRule]: ...

    async def apply_change(self, actor: Any, request: Any) -> object: ...

    async def test(self, actor: Any, connection: str, tool: str, arguments: dict, assistant: str = "",
                   channel: str = "portal", draft: ToolRule | None = None) -> Verdict: ...


class McpLookup(Protocol):
    """Aynı işlemde kurumun MCP bağlantıları ve katalogları (M6 K3): studio (onaylı bağlantı, yazma araçları, bağımlılık
    uyarısı), conversations (çağrı planı)."""

    async def list(self) -> list[McpConnection]: ...

    async def catalog(self, connection_id: UUID) -> list[McpTool]: ...
