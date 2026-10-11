"""Asistanı müşteri uygulamasına gömme (docs/03 › Gömme, ADR-020): saf kurallar.

Müşteri arka ucu API anahtarıyla kısa ömürlü bir oturum belirteci alır; tarayıcı yalnızca bu opak
belirteci görür (anahtar asla). Belirteç tek asistana, tek kiracıya bağlı; iframe yalnızca asistanın
izinli kaynaklarınca çerçevelenebilir (CSP frame-ancestors).
"""
from __future__ import annotations

import hashlib
import re
import secrets
from dataclasses import dataclass
from datetime import datetime
from urllib.parse import urlsplit
from uuid import UUID

from hisar_core.errors import AppError

MAX_ORIGINS = 10
TOKEN_PREFIX = "hes_"
_GROUP = re.compile(r"[a-z0-9][a-z0-9_-]{0,40}")
_HOST = re.compile(r"(?:\*\.)?(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)*[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
# Geliştirme adresleri düz http olabilir; gerisi https (izinli kaynak düz http ise belirteç ağda açık gider)
_DEV_HOST = re.compile(r"(?:localhost|127\.0\.0\.1|(?:.+\.)?localhost|(?:.+\.)?test)")


@dataclass(frozen=True)
class EmbedSettings:
    enabled: bool = False
    origins: tuple[str, ...] = ()
    write_enabled: bool = False   # ADR-046: pencerede onaylı yazma (ziyaretçi kimliği verilen oturumda)
    environment: str = "production"   # ADR-047: pencerenin varsayılan ortamı (test | production)


@dataclass(frozen=True)
class EmbedSession:
    tenant_id: UUID
    assistant_id: UUID
    assistant_slug: str
    assistant_name: str
    groups: tuple[str, ...]
    restricted: bool          # grup verildiyse: yalnızca bu grupların gördüğü bağlı koleksiyonlar
    origins: tuple[str, ...]
    expires_at: datetime
    preview: bool = False     # portal önizlemesi: gömme kapalıyken de açılır, yalnızca portalın adresinde
    user_id: str | None = None    # ADR-046: müşterinin sunucusunun verdiği ziyaretçi kimliği (onay ve denetim)
    user_name: str | None = None
    environment: str = "production"   # ADR-047: test → `assistant:<ad>@test`

    @property
    def model(self) -> str:
        return f"assistant:{self.assistant_slug}" + ("@test" if self.environment == "test" else "")


def clean_origin(raw: str) -> str:
    """`https://ik.firma.com[:port]` ya da `https://*.firma.com`; yol, sorgu, kullanıcı bilgisi yok."""
    value = raw.strip().rstrip("/").lower()
    parts = urlsplit(value)
    host = parts.hostname or ""
    if (parts.scheme not in ("https", "http") or parts.path or parts.query or parts.fragment
            or parts.username or parts.password or not _HOST.fullmatch(host)):
        raise AppError("validation_error", 422, f"Geçersiz adres: {raw.strip()[:80]} (ör. https://ik.firma.com)")
    if parts.scheme == "http" and not _DEV_HOST.fullmatch(host.removeprefix("*.")):
        raise AppError("validation_error", 422, f"Adres https olmalı: {raw.strip()[:80]}")
    try:
        port = parts.port
    except ValueError:
        raise AppError("validation_error", 422, f"Geçersiz port: {raw.strip()[:80]}") from None
    return f"{parts.scheme}://{host}" + (f":{port}" if port else "")


_VISITOR = re.compile(r"[A-Za-z0-9@._:+-]{1,120}")


def clean_visitor(user_id: str | None, name: str | None) -> tuple[str | None, str | None]:
    """Ziyaretçinin kurum içi kimliği (ör. personel no, e-posta): onay ve denetim kaydında görünür."""
    if user_id is None:
        return None, None
    uid = user_id.strip()
    if not _VISITOR.fullmatch(uid):
        raise AppError("validation_error", 422, "user.id: harf, rakam ve @ . _ : + - (en çok 120)")
    clean_name = " ".join((name or "").split())[:80] or None
    return uid, clean_name


ENVIRONMENTS = ("test", "production")


def clean_environment(raw: str | None) -> str | None:
    if raw is None:
        return None
    if raw not in ENVIRONMENTS:
        raise AppError("validation_error", 422, "Ortam: test ya da production")
    return raw


def clean_settings(enabled: bool, origins: list[str], write_enabled: bool = False,
                   environment: str = "production") -> EmbedSettings:
    cleaned = tuple(dict.fromkeys(clean_origin(o) for o in origins if o.strip()))
    if len(cleaned) > MAX_ORIGINS:
        raise AppError("validation_error", 422, f"En fazla {MAX_ORIGINS} izinli adres")
    if enabled and not cleaned:
        raise AppError("validation_error", 422, "Gömmeyi açmak için en az bir izinli adres gir")
    return EmbedSettings(enabled, cleaned, bool(write_enabled), clean_environment(environment) or "production")


def clean_groups(groups: list[str] | None) -> tuple[tuple[str, ...], bool]:
    """Müşteri arka ucunun verdiği kullanıcı grupları. None → kısıtsız (API anahtarı gibi: bağlı
    koleksiyonların hepsi); liste (boş dahil) → yalnızca bu grupların gördüğü bağlı koleksiyonlar."""
    if groups is None:
        return (), False
    cleaned = tuple(dict.fromkeys(g.strip().lower() for g in groups))
    if len(cleaned) > 20 or not all(_GROUP.fullmatch(g) for g in cleaned):
        raise AppError("validation_error", 422, "Gruplar küçük harf, rakam, - ve _ ile; en fazla 20")
    return cleaned, True


def clean_ttl(ttl_s: int | None, max_ttl_s: int) -> int:
    ttl = ttl_s or max_ttl_s
    if not 60 <= ttl <= max_ttl_s:
        raise AppError("validation_error", 422, f"Süre 60–{max_ttl_s} saniye olmalı")
    return ttl


def new_token() -> str:
    return TOKEN_PREFIX + secrets.token_urlsafe(32)


def token_digest(token: str) -> str | None:
    """Saklanan yalnızca özet: Redis dökümü belirteci vermez. Biçimsiz belirteç → None."""
    if not token.startswith(TOKEN_PREFIX) or not 40 <= len(token) <= 80:
        return None
    return hashlib.sha256(token.encode()).hexdigest()


def frame_ancestors(origins: tuple[str, ...]) -> str:
    return " ".join(origins) if origins else "'none'"
