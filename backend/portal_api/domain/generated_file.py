"""Sandbox'ta üretilen dosya (ADR-042): yalnızca üreten kullanıcı (ya da kurum yöneticisi) indirir; süresi dolunca
süpürücü siler. Tarayıcıda satır içi açılmaz: her zaman indirme, türü beyaz listede değilse octet-stream."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

# Tarayıcıda çalıştırılabilir / betik taşıyabilen türler (html, svg, js…) asla kendi türüyle dönmez
SAFE_TYPES = frozenset({
    "application/pdf", "text/csv", "text/plain", "application/json", "image/png", "image/jpeg",
    "application/zip",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/vnd.openxmlformats-officedocument.presentationml.presentation",
})


@dataclass(frozen=True)
class GeneratedFile:
    id: UUID
    user_subject: str
    assistant_slug: str
    name: str
    size: int
    content_type: str
    object_key: str
    created_at: datetime
    expires_at: datetime

    @property
    def served_type(self) -> str:
        return self.content_type if self.content_type in SAFE_TYPES else "application/octet-stream"
