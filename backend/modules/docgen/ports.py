"""docgen modülünün portları (ANAYASA §4, §5): kurum sunum şablonlarının saklanan kaydı (göç 0121), deposu, kiracı
işlemi birimi ve şablon dosyası deposu (docgen-service); docgen-service'in nesne deposu, paket denetçisi, logo
temizleyicisi ve çizicisi (python-pptx adaptörleri; senkron, servis `to_thread` ile çağırır).

Depo kiracıyı kurucuda alır ve her SQL'de `tenant_id` süzer (§7.1); bileşim tek `tenant_session` içinde kurar.
`inventory` jsonb'nin biçimi docgen alanınındır (`domain/inventory.py`): depo JSON nesnesini aynen saklar ve döner.
Nesne anahtarı (`docgen/<kurum>/<kimlik>`) sunucuda üretilir; satırın anahtarı, özeti ve envanteri yazıldıktan sonra
değişmez (security koşul 3, 4).
"""
from __future__ import annotations

from collections.abc import Awaitable, Callable, Mapping, Sequence
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID

from hisar_core.limits import Limit
from modules.docgen.domain.catalog import SlidePlan
from modules.docgen.domain.layout import TemplateLayout
from modules.platform.contract import AuditLog, Idempotency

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

    @property
    def has_logo(self) -> bool:
        return self.logo_key is not None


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


class DocgenUnit(Protocol):
    """Şablon yönetiminin kiracı işlemi: docgen tablosu + denetim kaydı ve idempotency (platform sözleşmesi) +
    kısıtlar. Bileşim sağlar (portal-api, `apps/portal_api/wiring/docgen.py`)."""
    @property
    def presentation_templates(self) -> TemplateRepository: ...
    @property
    def audit(self) -> AuditLog: ...
    @property
    def idempotency(self) -> Idempotency: ...
    async def effective_limits(self) -> Mapping[Limit, int]: ...
    async def allow_presentations(self, *, allowed: bool, by: str, reason: str) -> None:
        """Kurumun sunum anahtarı (`Limit.PRESENTATIONS_ALLOWED`, GY 9e): kurumun kendi değişikliği, platform aralığı
        içinde; `limit.changed` denetim kaydı aynı işlemde. Bu birimden başka kısıt yazılmaz."""
        ...


DocgenScope = Callable[[UUID], AbstractAsyncContextManager[DocgenUnit]]


@dataclass(frozen=True, kw_only=True)
class StoredTemplate:
    """docgen-service'in doğrulayıp sakladığı şablon: anahtar, saklanan baytların boyutu ve özeti, envanter."""
    object_key: str
    inventory: JsonObject
    size: int
    sha256: str


class TemplateFiles(Protocol):
    """Şablon ve logo dosyaları (docgen-service, B3 HTTP; adım 6). Dosyayı yalnızca docgen-service açar ve nesne
    deposuna yazar; anahtar kurum (iş belirtecindeki) ve verilen kimlikten kurulur (`object_key`). Reddi `AppError`
    (`presentation_template_invalid`, `template_macro`, `template_external_link`, `template_has_slides`,
    `template_too_large`, `logo_invalid`)."""

    async def store_template(self, tenant_id: UUID, template_id: UUID, content: bytes) -> StoredTemplate:
        """.pptx / .potx'u doğrular (.potx yüklemede .pptx'e çevrilir), `docgen/<kurum>/<template_id>`'e koyar."""
        ...

    async def store_logo(self, tenant_id: UUID, logo_id: UUID, content: bytes) -> str:
        """PNG / JPEG'i meta verisiz yeniden kodlar, `docgen/<kurum>/<logo_id>`'e koyar (aynı kimlik üzerine yazar);
        anahtarı döner."""
        ...

    async def delete(self, tenant_id: UUID, key: str) -> None:
        """Nesneyi siler; olmayan nesne başarıdır (idempotent). Kurum öneki dışındaki anahtar reddedilir."""
        ...


# --- docgen-service ----------------------------------------------------------------------------------------------
TenantLimits = Callable[[UUID], Awaitable[Mapping[Limit, int]]]
TemplateRecords = Callable[[UUID], AbstractAsyncContextManager[TemplateRepository]]
"""Kurumun şablon kayıtlarını okuyan kiracı işlemi (docgen-service yalnızca okur; satırı portal-api yazar)."""


class TemplateObjects(Protocol):
    """docgen nesne deposu (`docgen/<kurum>/<kimlik>`; nesne deposu kullanıcısı `docgen`). Olmayan nesne None;
    silme idempotent."""
    async def put(self, key: str, data: bytes, content_type: str) -> None: ...
    async def get(self, key: str) -> bytes | None: ...
    async def delete(self, key: str) -> None: ...


@dataclass(frozen=True, kw_only=True)
class CheckedTemplate:
    """İzin listesinden ve envanter kuralından geçmiş paket: saklanacak baytlar (.potx ise çevrilmiş) ve düzeni."""
    data: bytes
    layout: TemplateLayout


class TemplateInspector(Protocol):
    def inspect(self, data: bytes, unpacked_max: int) -> CheckedTemplate:
        """.potx çevirisi → izin listesi → envanter (bu sırayla, security koşul 3). Red
        `domain.package.TemplateRejectedError`."""
        ...


class LogoCleaner(Protocol):
    def clean(self, data: bytes) -> bytes:
        """PNG / JPEG'i güvenli açıcıdan geçirip meta verisiz PNG'ye yeniden kodlar; red `AppError(logo_invalid)`."""
        ...


class DeckDrawer(Protocol):
    def draw(self, template: bytes, plans: Sequence[SlidePlan], title: str, logo: bytes | None) -> bytes:
        """Denetlenmiş planları şablonla .pptx'e çizer (yerel grafik, `fit_text` + modüldeki yazı tipi)."""
        ...

    def preview(self, template: bytes, plans: Sequence[SlidePlan], title: str) -> str:
        """Aynı kutulardan HTML önizleme."""
        ...
