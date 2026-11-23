"""Asistanı müşteri uygulamasına gömme (docs/03 › Gömme, ADR-020): oturum ve belirteç kuralları (saf). Ayar studio'da.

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
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.resource_access import effective_groups
from modules.platform.contract import is_group_path

TOKEN_PREFIX = "hes_"
TOKEN_LEN_MIN, TOKEN_LEN_MAX = 40, 80     # önek + token_urlsafe(32) (43); biçimsiz belirteç özetlenmez
GROUPS_MAX = 20
TTL_MIN_S = 60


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


def clean_groups(groups: list[str] | None) -> tuple[tuple[str, ...], bool]:
    """Müşteri arka ucunun verdiği kullanıcı grupları. None → kısıtsız (API anahtarı gibi: bağlı
    koleksiyonların hepsi); liste (boş dahil) → yalnızca bu grupların gördüğü bağlı koleksiyonlar. Grup adı yol
    (`departman/finans`); oturum üst yollarıyla açılmış hâlini taşır (YT3 K4: kurumun imzaladığı grup da ağaçta)."""
    if groups is None:
        return (), False
    cleaned = tuple(dict.fromkeys(g.strip().lower().strip("/") for g in groups))
    if len(cleaned) > GROUPS_MAX or not all(is_group_path(g) for g in cleaned):
        raise AppError("validation_error", 422,
                       "Gruplar küçük harf, rakam, - ve _ ile; alt grup / ile (departman/finans); "
                       f"en fazla {GROUPS_MAX}")
    return effective_groups(cleaned), True


def clean_ttl(ttl_s: int | None, max_ttl_s: int) -> int:
    ttl = ttl_s or max_ttl_s
    if not TTL_MIN_S <= ttl <= max_ttl_s:
        raise AppError("validation_error", 422, f"Süre {TTL_MIN_S}–{max_ttl_s} saniye olmalı")
    return ttl


def new_token() -> str:
    return TOKEN_PREFIX + secrets.token_urlsafe(32)


def token_digest(token: str) -> str | None:
    """Saklanan yalnızca özet: Redis dökümü belirteci vermez. Biçimsiz belirteç → None."""
    if not token.startswith(TOKEN_PREFIX) or not TOKEN_LEN_MIN <= len(token) <= TOKEN_LEN_MAX:
        return None
    return hashlib.sha256(token.encode()).hexdigest()


def frame_ancestors(origins: tuple[str, ...]) -> str:
    return " ".join(origins) if origins else "'none'"
