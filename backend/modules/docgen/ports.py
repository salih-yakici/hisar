"""docgen modülünün portları (ANAYASA §4, §5): kurum sunum şablonlarının saklanan kaydı (göç 0121) ve deposu.

Depo kiracıyı kurucuda alır ve her SQL'de `tenant_id` süzer (§7.1); bileşim tek `tenant_session` içinde kurar.
`inventory` jsonb'nin biçimi docgen alanınındır (`domain/inventory.py`): depo JSON nesnesini aynen saklar ve döner.
Nesne anahtarı (`docgen/<kurum>/<kimlik>`) sunucuda üretilir; satırın anahtarı, özeti ve envanteri yazıldıktan sonra
değişmez (security koşul 3, 4).
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID

JsonObject = Mapping[str, object]
OBJECT_PREFIX = "docgen"


def object_key(tenant_id: UUID, object_id: UUID) -> str:
    """Şablon ve logo nesnesinin anahtarı: kurum öneki ve sunucuda ayrılan kimlik; dosya adı ve gövde alanı
    kullanılmaz (security koşul 4; göç 0121 CHECK'i aynı biçimi ister)."""
    return f"{OBJECT_PREFIX}/{tenant_id}/{object_id}"


@dataclass(frozen=True, kw_only=True)
class NewTemplate:
    """Doğrulanmış ve nesne deposuna konmuş şablonun satırı (kimlik ve anahtar önce ayrılmıştır)."""
    id: UUID
    name: str
    object_key: str
    inventory: JsonObject
    size: int
    sha256: str
    created_by: UUID | None
    is_default: bool = False


@dataclass(frozen=True, kw_only=True)
class TemplateRecord:
    id: UUID
    name: str
    is_default: bool
    object_key: str
    logo_key: str | None
    inventory: JsonObject
    size: int
    sha256: str
    created_by: UUID | None
    created_at: datetime
    updated_at: datetime


class TemplateRepository(Protocol):
    async def list(self) -> list[TemplateRecord]:
        """Varsayılan önce, sonra ada göre."""
        ...

    async def get(self, template_id: UUID) -> TemplateRecord | None:
        """Başka kurumun kimliği de None (RLS + `tenant_id` süzgeci)."""
        ...

    async def get_default(self) -> TemplateRecord | None: ...
    async def count(self) -> int: ...
    async def create(self, template: NewTemplate) -> TemplateRecord:
        """`is_default` ise önceki varsayılan aynı işlemde düşer."""
        ...

    async def rename(self, template_id: UUID, name: str) -> TemplateRecord | None: ...
    async def set_default(self, template_id: UUID | None) -> bool:
        """Varsayılanı bu şablona taşır (eskisi aynı işlemde düşer); None → kurumda varsayılan kalmaz (Hisar
        şablonu). Şablon yoksa False."""
        ...

    async def set_logo(self, template_id: UUID, logo_key: str | None) -> TemplateRecord | None:
        """Logo anahtarını yazar; şablon yoksa None."""
        ...

    async def delete(self, template_id: UUID) -> bool: ...
