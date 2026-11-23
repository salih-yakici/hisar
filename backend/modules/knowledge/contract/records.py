"""knowledge sözleşmesi — kayıtlar ve erişim kuralları (saf; konuşma, harness ve portal kullanır). Diğer modüller
yalnızca `modules.knowledge.contract` import eder."""
from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.identity import Actor, Principal
from hisar_core.permissions import Perm
from hisar_core.resource_access import Grants, Level, level, use_groups

# --- Koleksiyon ve doküman (docs/03 › Koleksiyonlar ve dokümanlar) ---------------------------------------------
FILENAME_MAX = 200
MAX_COLLECTIONS = 20      # tek aramada / asistanda en çok koleksiyon (OpenAPI max_length; studio ve harness da okur)


class DocumentStatus(StrEnum):
    PENDING = "pending"
    PROCESSING = "processing"
    READY = "ready"
    FAILED = "failed"


@dataclass(frozen=True)
class Collection:
    id: UUID
    tenant_id: UUID
    name: str
    description: str | None
    allowed_groups: tuple[str, ...]
    created_at: datetime
    updated_at: datetime
    document_count: int = 0
    ready_count: int = 0
    total_bytes: int = 0
    failed_count: int = 0          # kalıcı hata (taranmış PDF vb.) — "işleniyor" sayılmaz
    api_access: bool = False       # genel API (M2, K1 a): müşterinin API anahtarı görür; varsayılan kapalı
    # YT3 kademeleri (K1): allowed_groups kullanır; görür / düzenler / siler grupları. Yalnızca modül izniyle değişir.
    view_groups: tuple[str, ...] = ()
    edit_groups: tuple[str, ...] = ()
    delete_groups: tuple[str, ...] = ()
    # Arşiv (YT3 K12 b): aramada, asistanlarda ve sohbette kullanılmaz, alım durur; kalıcı silme yalnızca arşivden
    archived_at: datetime | None = None

    @property
    def grants(self) -> Grants:
        return Grants(self.allowed_groups, self.view_groups, self.edit_groups, self.delete_groups)


@dataclass(frozen=True)
class Document:
    id: UUID
    tenant_id: UUID
    collection_id: UUID
    filename: str
    mime_type: str
    object_key: str
    size_bytes: int
    sha256: str
    version: int
    status: DocumentStatus
    error: str | None
    page_count: int | None
    chunk_count: int
    created_at: datetime
    updated_at: datetime
    # Silinenler (YT3 K12 c): parçalar aramadan çıkmış; deleted_retention_days sonra süpürücü kalıcı siler
    deleted_at: datetime | None = None


@dataclass(frozen=True)
class DocumentSection:
    """Dokümanın indekslenmiş bir parçası (başlık yolu + sayfa + metin), okuma görünümü için."""
    heading_path: tuple[str, ...]
    page_from: int | None
    page_to: int | None
    content: str


@dataclass(frozen=True)
class DocumentContent:
    document: Document
    sections: tuple[DocumentSection, ...]
    truncated: bool


@dataclass(frozen=True)
class SearchHit:
    """Bulunan parça: içerik ve kaynağı (docs/06 › Bağlam derleme biçimi)."""
    content: str
    document_id: UUID
    filename: str
    heading_path: tuple[str, ...]
    page_from: int | None
    page_to: int | None
    score: float


@dataclass(frozen=True)
class UploadResult:
    document: Document
    replaced: bool
    unchanged: bool


@dataclass(frozen=True)
class ListedDocument:
    document: Document
    queue_position: int | None


# --- Erişim kuralları (saf; konuşma ve harness de kullanır) -----------------------------------------------------


def is_manager(principal: Principal) -> bool:
    return principal.can(Perm.CONTENT_VIEW_ALL)


def module_level(principal: Principal) -> Level | None:
    """Modül izninin kademe karşılığı (YT3): bütün koleksiyonları kapsar, kaynak bağı eksiltmez.
    `knowledge.collections.manage` → düzenler; `knowledge.collections.delete` → görür (arşivdekini kalıcı silmeyi
    ayrıca açar, düzenleme vermez — karar 10); `content.view_all` → kullanır."""
    if principal.can(Perm.COLLECTIONS_MANAGE):
        return Level.EDIT
    if principal.can(Perm.COLLECTIONS_DELETE):
        return Level.VIEW
    return Level.USE if is_manager(principal) else None


def access_level(principal: Principal, collection: Collection) -> Level | None:
    """Kişinin koleksiyondaki kademesi (`hisar_core.resource_access.level`); hiçbiri değilse None."""
    return level(principal.groups, collection.grants, module_level(principal))


def can_view(principal: Principal, collection: Collection) -> bool:
    """Koleksiyonu kullanabilir mi (kullanır ve üstü; ad tarihsel): soru, arama, sohbet."""
    return access_level(principal, collection) is not None


def can_change_access(principal: Principal) -> bool:
    """Kademe gruplarını ve genel API'yi yalnızca modül izni değiştirir (YT3: kaynak üzerinden genişleme yok)."""
    return principal.can(Perm.COLLECTIONS_MANAGE)


def require_level(principal: Principal, collection: Collection | None, needed: Level,
                  what: str = "Koleksiyon") -> Collection:
    """Kaynak kapısı (YT3 §4): kullanamıyorsa 404 (varlık sızmaz), kullanıp kademesi yetmiyorsa 403."""
    found = access_level(principal, collection) if collection is not None else None
    if collection is None or found is None:
        raise AppError("not_found", 404, f"{what} bulunamadı")
    if found < needed:
        raise AppError("forbidden", 403, "Bu koleksiyonda yetkin yetmiyor",
                       [{"field": "access", "issue": needed.name.lower()}])
    return collection


def require_active(collection: Collection) -> Collection:
    """Arşivdeki koleksiyon kullanılmaz (arama, sohbet, yükleme): 409 `collection_archived`."""
    if collection.archived_at is not None:
        raise AppError("collection_archived", 409, "Koleksiyon arşivde; önce arşivden çıkar")
    return collection


def acl_groups(collection: Collection) -> tuple[str, ...]:
    """Parçalardaki erişim grubu kopyası (`chunks.acl_groups`): kullanabilen grupların birleşimi, kullanır boşsa
    boş (herkes)."""
    return use_groups(collection.grants)


def search_groups(principal: Principal, collection: Collection) -> tuple[str, ...]:
    """Aramada rag-service'e giden gruplar. Modül izni olan koleksiyonun bütün dokümanlarını zaten görür;
    aramada da aynısını görsün diye parça ACL'inin grupları eklenir. Diğerleri yalnızca kendi gruplarıyla arar —
    asistanın ona vereceği cevabın kaynağı da bu olur."""
    if module_level(principal) is not None:
        return tuple(dict.fromkeys((*principal.groups, *acl_groups(collection))))
    return principal.groups


def audit_actor(principal: Principal) -> str:
    """Denetim kaydının `actor_type`'ı (audit_log kısıtı: user | assistant | system): API anahtarı → system,
    kim olduğu `detail.by`'da (agent-service'in API işlemleriyle aynı)."""
    return "user" if principal.actor is Actor.USER else "system"


def api_visible(collection: Collection) -> bool:
    """Genel RAG API'si (M2, K1 a): müşterinin API anahtarının kullanıcısı / grubu yok — yalnızca API'ye açık ve
    erişim grubu olmayan koleksiyon görünür (grup ACL'si delinmez; adları bile dönmez)."""
    return collection.api_access and not collection.allowed_groups and collection.archived_at is None


def clean_filename(raw: str | None) -> str:
    """Yalnızca görüntü adı (anahtar değil): yol parçaları ve kontrol karakterleri atılır (doküman ve sohbet eki)."""
    name = unicodedata.normalize("NFC", (raw or "").replace("\\", "/").rsplit("/", 1)[-1])
    name = "".join(ch for ch in name if unicodedata.category(ch)[0] != "C").strip()
    if not name or name in (".", ".."):
        raise AppError("validation_error", 422, "Dosya adı geçersiz")
    if len(name) > FILENAME_MAX:
        stem, dot, ext = name.rpartition(".")
        name = (stem[: FILENAME_MAX - len(ext) - 1] + dot + ext) if dot else name[:FILENAME_MAX]
    return name
