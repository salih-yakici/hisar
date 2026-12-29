"""sandbox sözleşmesi (ANAYASA §2, B2; HS, M1): kod çalıştırma ve ağ politikası.

İzin listesinin alan adı kuralı (ADR-053) burada, saf işlev olarak (emsal: `conversations.clean_metadata`,
`harness.fold_name`): kayıt, sandbox-service ve çıkış vekili aynı kuralı kullanır.
- Alan adı: küçük harf, IDNA (ASCII), en az iki etiket, IP / port / yol / kullanıcı yok.
- Joker yalnızca en solda ve alt alan için: `*.firma.com.tr` → `api.firma.com.tr`, `a.b.firma.com.tr`; kendisi
  (`firma.com.tr`) DEĞİL — ayrıca eklenir.
- İç adlar reddedilir: tek etiket, `localhost`, `.local`, `.internal`, `.localhost`, `.lan`, `.home.arpa`, `.arpa`.
- Kurumun kipi (IE, ADR-081): `allowlist` (izin listesi) ya da `open` (bütün genel internet, engel listesi dışında).
  Oturuma giden desenler: izin listesinde alan adları; açık kipte `*` ve engellenenler `!` önekiyle (`!x.com`,
  `!*.x.com`). Engel önce gelir. Kipten bağımsız: yalnızca HTTPS, iç / özel adrese çözülen ad reddedilir (vekil).
"""
from __future__ import annotations

import ipaddress
import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Protocol
from uuid import UUID

DOMAIN_LABELS_MIN = 2                     # tek etiketli (iç) ad reddedilir
JOB_TOKEN_AUDIENCE = "sandbox-service"    # iş belirtecinin (kasada imzalı) sandbox-service hedef kitlesi


class InternetMode(StrEnum):
    """Kurumun internet kipi (IE, ADR-081): yalnızca izin listesi | engel listesi dışında bütün genel internet."""
    ALLOWLIST = "allowlist"
    OPEN = "open"


class DomainKind(StrEnum):
    """Alan adı listesinin türü (IE): izin listesi | açık kipteki engel listesi."""
    ALLOW = "allow"
    BLOCK = "block"


KINDS = tuple(DomainKind)


class SandboxPolicy(Protocol):
    """Kurumun sandbox ağ politikası, oturuma giden desenler olarak (göç 0046, 0074; RLS): izin listesinde alan adları
    (kayıt yoksa boş: ağ kapalı); açık kipte `*` ve `!` önekli engellenenler. Tekil, kararlı sırayla."""

    async def list(self, tenant_id: UUID) -> tuple[str, ...]: ...


@dataclass(frozen=True)
class SandboxDomain:
    """İzin listesinin bir satırı (ADR-053): kod çalıştırmada HTTPS ile çıkılabilecek alan adı ya da alt alan jokeri."""
    id: UUID
    domain: str
    note: str | None
    created_by: str | None
    created_at: datetime
    kind: DomainKind = DomainKind.ALLOW


@dataclass(frozen=True)
class SkippedDomain:
    """Toplu eklemede eklenmeyen girdi (IE): `invalid` (biçim), `exists` (listede var), `duplicate` (girdide
    yinelenen)."""
    domain: str
    reason: str


@dataclass(frozen=True)
class BulkAdded:
    added: list[SandboxDomain]
    skipped: list[SkippedDomain]


class SandboxDomains(Protocol):
    """İzin listesinin yönetimi (M1 adım 2; yetki — owner / admin — çağıranda). Biçim tek yerde: alan adı
    normalleştirilir (küçük harf, IDNA, şema / yol atılır); IP, port, yol, iç adlar `sandbox_domain_invalid`.
    Değişiklik denetime yazılır, bir sonraki çalıştırmadan geçerlidir."""

    async def list(self, tenant_id: UUID) -> list[SandboxDomain]:
        """İki türün satırları (`kind`); ekran kipe göre birini gösterir."""
        ...

    async def add(self, tenant_id: UUID, domain: str, note: str | None, actor: str,
                  kind: str = "allow") -> SandboxDomain:
        """Aynısı (aynı türde) `sandbox_domain_exists` (409); sınır tür başına `sandbox_domains_per_tenant`
        (`sandbox_domain_limit_reached`)."""
        ...

    async def add_many(self, tenant_id: UUID, domains: list[str], note: str | None, actor: str,
                       kind: str = "allow") -> BulkAdded:
        """Toplu ekleme (IE): geçersiz, var olan ve yinelenen girdiler atlanır (nedeniyle); geri kalanlar tek
        transaction'da eklenir. Eklenecekler sınırı aşarsa hiçbiri eklenmez (`sandbox_domain_limit_reached`)."""
        ...

    async def delete(self, tenant_id: UUID, domain_id: UUID, actor: str) -> None:
        """Yoksa `not_found` (404)."""
        ...

    async def mode(self, tenant_id: UUID) -> InternetMode:
        """Kurumun kipi (IE); seçilmemişse `allowlist`."""
        ...

    async def set_mode(self, tenant_id: UUID, mode: str, actor: str) -> InternetMode:
        """Kip değişir, denetime yazılır (`sandbox.internet_mode_changed`, eski → yeni); geçersiz kip
        `validation_error`. Bir sonraki çalıştırmadan geçerli."""
        ...


# --- Oturum (ADR-042; M1 adım 3): harness'in sandbox'ı kullandığı yüz -----------------------------------------


@dataclass(frozen=True)
class ExecOutcome:
    exit_code: int | None
    stdout: str
    stderr: str
    duration_ms: int
    timed_out: bool
    truncated: bool


@dataclass(frozen=True)
class WorkspaceSpec:
    """Konuşmanın kalıcı çalışma alanı (ADR-053; M1 adım 5): kimlik konuşma, sınırlar kurumun kısıtlarından."""
    id: UUID
    max_mb: int                  # sandbox_workspace_mb: çalıştırma sonunda ölçülür, aşan alan saklanmaz
    ttl_s: int                   # sandbox_workspace_ttl_min: son kullanımdan sonra silinir
    max_count: int               # sandbox_workspaces_per_tenant: kurumun aynı anda tuttuğu alan


@dataclass(frozen=True)
class SandboxSession:
    id: str
    isolation: str               # gvisor | runc-dev
    persistent: bool = False     # alan sandbox'ta kalıcı (agent-sandbox); değilse çağıran kendisi saklar (Docker yolu)
    resumed: bool = False        # konuşmaya bağlı tarayıcı açık bulundu: sayfa durumu sürüyor (TA)


class Sandboxes(Protocol):
    """sandbox-service (iç ağ, servis belirteci). Oturum = kısa ömürlü, yalıtılmış sandbox (bugün Docker konteyneri,
    M1 sonunda agent-sandbox claim'i); kurumun izni ve sınırlarıyla."""

    async def open(self, tenant_id: UUID, limits: dict[str, int], concurrency: int,
                   domains: tuple[str, ...] = (), workspace: WorkspaceSpec | None = None,
                   *, browser: bool = False, key: str | None = None) -> SandboxSession:
        """`domains`: ağ izin listesi (ADR-053); boş = ağsız. `workspace`: konuşmanın kalıcı alanı; destekleniyorsa
        oturum o alanda açılır (`persistent`), kapanınca askıya alınır. Konuşmanın alanı başka çalıştırmada açıksa
        `sandbox_busy`. `browser` (TA, ADR-078): tarayıcılı oturum — izin listesi şart (`browser_not_configured`);
        `key` verilirse konuşmaya bağlı: aynı anahtarla açık oturum sürer (`resumed`), onay beklerken sayfa kalır."""
        ...

    async def browser_endpoint(self, tenant_id: UUID, session_id: str) -> tuple[str, dict[str, str]]:
        """Tarayıcılı oturumun MCP ucu ve isteğe eklenecek başlıklar (servis belirteci, kısa ömürlü kurum bildirimi: her
        çağrıda yeniden alınır; geçit pod'a aktarır)."""
        ...

    async def exec(self, tenant_id: UUID, session_id: str, argv: list[str],
                   timeout_s: int | None = None) -> ExecOutcome: ...

    async def put_files(self, tenant_id: UUID, session_id: str, files: dict[str, bytes]) -> None: ...

    async def get_file(self, tenant_id: UUID, session_id: str, path: str) -> bytes | None: ...

    async def list_files(self, tenant_id: UUID, session_id: str, path: str) -> list[tuple[str, int]]: ...

    async def renew(self, tenant_id: UUID, session_id: str) -> None:
        """Süren koşunun kod oturumunu yaşatır (CAK). Süreyi servis belirler; biten oturum
        `sandbox_session_not_found`."""
        ...

    async def pack(self, tenant_id: UUID, session_id: str, max_bytes: int) -> bytes:
        """Çalışma alanının sıkıştırılmış arşivi; platformun klasörleri (`input/`, `skills/`, `.hisar/`) girmez.
        `max_bytes` aşılırsa `sandbox_file_too_large`."""
        ...

    async def unpack(self, tenant_id: UUID, session_id: str, data: bytes) -> None:
        """Arşivi alana açar, var olan dosyanın üstüne yazmaz; bozuk ya da sığmayan arşiv `sandbox_write_failed`."""
        ...

    async def close(self, tenant_id: UUID, session_id: str) -> None:
        """Olmayan oturum sessiz; kapatılamazsa hata (oturum ömrü dolunca kendiliğinden biter)."""
        ...


# --- Alan adı kuralı ------------------------------------------------------------------------------------------

MAX_DOMAIN = 253
_LABEL = re.compile(r"^(?!-)[a-z0-9-]{1,63}(?<!-)$")
_INTERNAL_SUFFIXES = ("localhost", "local", "internal", "lan", "home.arpa", "arpa", "intranet", "corp")


class DomainError(ValueError):
    pass


def clean_domain(raw: str) -> str:
    """Kullanıcı girdisi → saklanacak biçim. Geçersizse DomainError (Türkçe neden)."""
    value = (raw or "").strip().lower().rstrip(".")
    for prefix in ("https://", "http://"):
        if value.startswith(prefix):
            value = value[len(prefix):].rstrip("/")
    if not value:
        raise DomainError("Alan adı boş olamaz")
    if any(c in value for c in "/:@?#[] \t"):
        raise DomainError("Yalnızca alan adı yaz (yol, port ya da kullanıcı olmadan)")
    wildcard = value.startswith("*.")
    host = value[2:] if wildcard else value
    if "*" in host:
        raise DomainError("Joker yalnızca en solda olabilir: *.firma.com.tr")
    try:
        ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        raise DomainError("IP adresi eklenemez; alan adı yaz")
    try:
        host = host.encode("idna").decode("ascii")
    except UnicodeError:
        raise DomainError("Alan adı geçersiz") from None
    labels = host.split(".")
    if len(labels) < DOMAIN_LABELS_MIN or not all(_LABEL.match(x) for x in labels) or labels[-1].isdigit():
        raise DomainError("Alan adı geçersiz (ör. api.firma.com.tr)")
    if len(host) > MAX_DOMAIN:
        raise DomainError("Alan adı çok uzun")
    if any(host == s or host.endswith("." + s) for s in _INTERNAL_SUFFIXES):
        raise DomainError("İç ağ adları eklenemez")
    return ("*." if wildcard else "") + host


def clean_pattern(raw: str) -> str:
    """Oturuma giden desen (IE): `*` (açık kip), `!<alan adı>` (engel) ya da alan adı; alan adı kuralı aynı."""
    value = (raw or "").strip()
    if value == "*":
        return value
    if value.startswith("!"):
        return "!" + clean_domain(value[1:])
    return clean_domain(value)


def _matches(name: str, pattern: str) -> bool:
    if pattern.startswith("*."):
        return name.endswith(pattern[1:]) and len(name) > len(pattern) - 1
    return name == pattern


def host_allowed(host: str, patterns: list[str] | tuple[str, ...]) -> bool:
    """CONNECT hedefindeki ad izinli mi (büyük / küçük harf ve sondaki nokta önemsiz): `!` önekli engel her şeyden
    önce, `*` bütün adlar (açık kip, IE), yoksa izin listesi."""
    name = (host or "").strip().lower().rstrip(".")
    if not name:
        return False
    try:
        name = name.encode("idna").decode("ascii")
    except UnicodeError:
        return False
    if any(_matches(name, p[1:]) for p in patterns if p.startswith("!")):
        return False
    return any(p == "*" or _matches(name, p) for p in patterns if not p.startswith("!"))


def workspace_key(tenant_id: UUID, conversation_id: UUID) -> str:
    """Konuşmanın çalışma alanı arşivi (CAK, ADR-053 ek): anahtar yalnız burada, kimliklerden kurulur."""
    return f"workspaces/{tenant_id}/{conversation_id}.tgz"


class SandboxFiles(Protocol):
    """Sandbox dosyaları (ADR-042): ham ek yaz / sil, üretilen dosyayı oku (portal; kiracı öneki çağıranda); silinen
    konuşmaların çalışma alanı arşivini sil (CAK)."""

    async def put_raw(self, key: str, data: bytes, content_type: str) -> None: ...

    async def delete_raw(self, key: str) -> None: ...

    async def read_generated(self, key: str) -> bytes | None: ...

    async def delete_workspaces(self, tenant_id: UUID, conversation_ids: Sequence[UUID]) -> None:
        """Olmayan arşiv sorun değil; depo erişilemezse `storage_unavailable` (kalanı süpürücü siler)."""
        ...
