"""Sohbet resmi (GR, K6, K8): temizlenmiş resim `conversations` kovasında `images/<kurum>/<kişi>/<ek>` anahtarıyla,
konuşmayla yaşar ve konuşmayla gider. Anahtar yalnızca sunucuda üretilir; hiçbir yanıtta dönmez.

- Kişi bölümü Keycloak konusunun (`subject`) özetidir: deterministik (kişi çıkarılınca `platform.user_removed`
  olayındaki konudan aynı önek bulunur) ve yol güvenli (yalnızca onaltılık; `/`, `..` taşımaz).
- `ImageReader`: agent-service ve runs-worker resmi okur (yalnızca okuma yetkili depo kullanıcısıyla); kurumun öneki
  dışındaki anahtar depoya sorulmaz.
- `ImageStore`: portal-api yazar / siler (yükleme, silme yolları, kişi olayı), ingest-worker süpürür (yaş, yetim,
  dizinde olmayan kurum). Satıcı tipi adaptör dışına çıkmaz.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID

IMAGES_PREFIX = "images/"
_PERSON_HEX = 32
_UUID = "[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
_KEY = re.compile(rf"images/({_UUID})/[0-9a-f]{{{_PERSON_HEX}}}/{_UUID}")
_TENANT_DIR = re.compile(rf"^images/({_UUID})/")


def person_segment(subject: str) -> str:
    """Kişinin önek bölümü: konunun SHA-256 özetinin ilk 32 onaltılığı. Boş konu hatadır (öneksiz silme olmaz)."""
    if not subject:
        raise ValueError("kişi konusu boş")
    return hashlib.sha256(subject.encode()).hexdigest()[:_PERSON_HEX]


def tenant_images_prefix(tenant_id: UUID) -> str:
    return f"{IMAGES_PREFIX}{tenant_id}/"


def person_images_prefix(tenant_id: UUID, subject: str) -> str:
    return f"{tenant_images_prefix(tenant_id)}{person_segment(subject)}/"


def image_key(tenant_id: UUID, subject: str, attachment_id: UUID) -> str:
    return f"{person_images_prefix(tenant_id, subject)}{attachment_id}"


def owned_by(tenant_id: UUID, key: str) -> bool:
    """Anahtar bu kurumun biçimli resim anahtarı mı (önek, kişi özeti, ek kimliği; başka hiçbir şey)."""
    found = _KEY.fullmatch(key)
    return found is not None and found.group(1) == str(tenant_id)


def tenant_of(key: str) -> UUID | None:
    """`images/<kurum>/…` anahtarının kurum kimliği; kurum bölümü UUID değilse None."""
    found = _TENANT_DIR.match(key)
    return UUID(found.group(1)) if found else None


@dataclass(frozen=True)
class StoredImage:
    key: str
    last_modified: datetime


class ImageReader(Protocol):
    async def read(self, tenant_id: UUID, key: str) -> bytes | None:
        """Kurumun resmi. Kurumun biçimli anahtarı değilse depoya sorulmaz (None); nesne yoksa None. Depoya
        ulaşılamazsa `AppError` `storage_unavailable` (502)."""
        ...


class ImageStore(Protocol):
    async def put(self, key: str, data: bytes) -> None:
        """Temizlenmiş resmi (WebP) yazar; ulaşılamazsa `storage_unavailable` (502)."""
        ...

    async def delete(self, keys: list[str]) -> None:
        """Olmayan nesneyi silmek başarıdır; ulaşılamazsa `storage_unavailable` (çağıran loglar, süpürücü toplar)."""
        ...

    async def delete_prefix(self, prefix: str) -> int:
        """Öneki taşıyan bütün nesneler (kişi ya da kurum öneki; `images/` altında, `/` ile biten)."""
        ...

    async def objects(self, prefix: str) -> list[StoredImage]:
        """Öneki taşıyan nesneler ve son değişme zamanları (süpürücü)."""
        ...
