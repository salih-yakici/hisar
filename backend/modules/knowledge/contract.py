"""knowledge sözleşmesi (ANAYASA §2, B2; HS, M2): koleksiyon, doküman, arama.

M2: koleksiyon / doküman tipleri, erişim kuralları ve portalın kullandığı servis sözleşmeleri (`Collections`,
`Documents`, `CollectionSearch`) burada; uygulamaları modülün `services/`'inde. Portalın kiracı işlemine tablolar
`KnowledgeTablesFor` ile bağlanır (SQL modülün adaptörlerinde).

Olaylar FK yerine (HS adım 3, K2): tüketiciler kendi tablolarındaki bağı kendileri temizler (B1, B4).
Okuma sözleşmesi `Library`: harness'in koleksiyon ve dokümanları okuduğu tek yol (HS 4a); evaluation'ın soru
önerisi pasajları (H19).
"""
from __future__ import annotations

import unicodedata
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Any, BinaryIO, ClassVar, Protocol
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.identity import Actor, Principal
from hisar_core.jobs import Job
from hisar_core.permissions import Perm
from hisar_core.resource_access import Grants, Level, level

# --- İndeksleme işi (ANAYASA §5, §8; H17): portal-api kuyruğa koyar, ingest-worker yürütür ----------------------
# İş kimliği deterministik: aynı sürüm iki kez kuyruğa girmez. Kuyruk kiracı başına bölümlü: bir kurumun toplu
# yüklemesi diğerlerini bekletmez.
INGEST_APP = "hisar-ingest"
INGEST_QUEUE = "ingest"
INGEST_WORKFLOW = "knowledge.ingest"


def ingest_job_id(document_id: UUID, version: int) -> str:
    return f"ingest:{document_id}:{version}"


def ingest_job(tenant_id: UUID, document_id: UUID, version: int) -> Job:
    return Job(app=INGEST_APP, queue=INGEST_QUEUE, workflow=INGEST_WORKFLOW,
               job_id=ingest_job_id(document_id, version), args=(tenant_id, document_id, version),
               partition=str(tenant_id))


# --- Dosyadan düz metin (ADR-038: sohbet eki; conversations kullanır) ------------------------------------------


class DocumentUnreadable(Exception):
    """Dosya okunamadı; `code` ayrıştırıcının kodu (ör. `encrypted_pdf`, `empty_document`, `parse_failed`)."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class DocumentReader(Protocol):
    """Doküman türünü tanır (uzantı + imza) ve ayrıştırıp düz metne çevirir (başlıklar `#`, tablolar `|`). Zip bombası
    denetimi çağıranın (`hisar_core.archive`); ayrıştırma CPU işi, çağıran iş parçacığında ve süre sınırıyla koşar."""

    def detect(self, filename: str, file: BinaryIO) -> str | None:
        """Tür değeri (ör. `pdf`); desteklenmiyorsa None."""
        ...

    def plain_text(self, kind: str, data: bytes) -> str:
        """Hata: DocumentUnreadable."""
        ...


@dataclass(frozen=True)
class CollectionDeleted:
    """Koleksiyon silindi (dokümanları ve parçalarıyla). Tüketiciler: studio (asistan bağı), conversations
    (koleksiyonla açılan konuşmalar ve geri bildirimleri)."""
    NAME: ClassVar[str] = "knowledge.collection_deleted"
    tenant_id: UUID
    collection_id: UUID

    @property
    def key(self) -> str:
        return str(self.collection_id)

    def args(self) -> tuple[str, ...]:
        return (str(self.tenant_id), str(self.collection_id))


# --- Okuma sözleşmesi: harness'in doküman kütüphanesi (HS adım 4a) ----------------------------------------------


@dataclass(frozen=True)
class DocumentInfo:
    id: UUID
    collection_id: UUID
    filename: str
    page_count: int | None
    chunk_count: int

@dataclass(frozen=True)
class DocumentText:
    info: DocumentInfo
    sections: tuple[tuple[tuple[str, ...], int | None, str], ...]   # (heading_path, page_from, içerik)


@dataclass(frozen=True)
class Passage:
    """Hazır bir dokümandan okunabilir bir parça (değerlendirme sorusu önerisi, H19)."""
    document_id: UUID
    filename: str
    heading_path: tuple[str, ...]
    content: str

class Library(Protocol):
    """Kiracının dokümanları — her çağrı kiracı + koleksiyon + grup süzgeçli (ANAYASA §7.1)."""

    async def visible_collections(self, tenant_id: UUID, groups: tuple[str, ...],
                                  requested: tuple[UUID, ...] | None) -> tuple[UUID, ...]: ...

    async def collection_grants(self, tenant_id: UUID,
                                collection_ids: tuple[UUID, ...]) -> tuple[tuple[UUID, ...], tuple[str, ...]]:
        """Asistana bağlı koleksiyonlar API anahtarı için yetkidir (docs/03): kiracıda var olanlar ve
        erişim gruplarının birleşimi (parça ACL'i bu gruplarla geçer)."""
        ...

    async def list_documents(self, tenant_id: UUID, collection_ids: tuple[UUID, ...]) -> list[DocumentInfo]: ...

    async def collection_names(self, tenant_id: UUID, collection_ids: tuple[UUID, ...]) -> tuple[str, ...]:
        """"Bulamadım" cevabında aranan koleksiyonlar (yalnızca çağıranın zaten erişebildikleri)."""
        ...

    async def read_document(self, tenant_id: UUID, collection_ids: tuple[UUID, ...], groups: tuple[str, ...],
                            document_id: UUID, page_from: int | None, page_to: int | None) -> DocumentText | None:
        ...

    async def sample_passages(self, tenant_id: UUID, collection_ids: tuple[UUID, ...], min_chars: int,
                              limit: int) -> list[Passage]:
        """Rastgele pasajlar: hazır dokümanlar, etkin parçalar, en az `min_chars`; tablo satırı ve dipnot değil.
        Grup süzgeci yok — yalnızca owner/admin işlemi (değerlendirme sorusu önerisi) çağırır."""
        ...


# --- Koleksiyon ve doküman (docs/03 › Koleksiyonlar ve dokümanlar) ---------------------------------------------
FILENAME_MAX = 200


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


def can_view(principal: Principal, collection: Collection) -> bool:
    """Koleksiyonu kim kullanabilir (YT3 kademe kuralı `hisar_core.resource_access`): `content.view_all` hepsini;
    diğerleri kullanır listesi boşsa ya da (etkin) grubu kesişirse."""
    module = Level.USE if is_manager(principal) else None
    return level(principal.groups, Grants(collection.allowed_groups), module) is not None


def search_groups(principal: Principal, collection: Collection) -> tuple[str, ...]:
    """Aramada rag-service'e giden gruplar. owner/admin koleksiyonun tüm dokümanlarını zaten görür
    (doküman listesi); aramada da aynısını görsün diye koleksiyonun grupları eklenir. member yalnızca kendi
    gruplarıyla arar — asistanın ona vereceği cevabın kaynağı da bu olur."""
    if is_manager(principal):
        return tuple(dict.fromkeys((*principal.groups, *collection.allowed_groups)))
    return principal.groups


def audit_actor(principal: Principal) -> str:
    """Denetim kaydının `actor_type`'ı (audit_log kısıtı: user | assistant | system): API anahtarı → system,
    kim olduğu `detail.by`'da (agent-service'in API işlemleriyle aynı)."""
    return "user" if principal.actor is Actor.USER else "system"


def api_visible(collection: Collection) -> bool:
    """Genel RAG API'si (M2, K1 a): müşterinin API anahtarının kullanıcısı / grubu yok — yalnızca API'ye açık ve
    erişim grubu olmayan koleksiyon görünür (grup ACL'si delinmez; adları bile dönmez)."""
    return collection.api_access and not collection.allowed_groups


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


# --- Tablolar: portalın kiracı işlemine bağlanır (SQL modülde) ---------------------------------------------------


class CollectionRepository(Protocol):
    async def ids(self) -> set[UUID]:
        """Tutarlılık göstergesi (HS): kiracının koleksiyon kimlikleri."""
        ...

    async def list(self) -> list[Collection]: ...

    async def get(self, collection_id: UUID) -> Collection | None: ...

    async def count(self) -> int: ...

    async def create(self, name: str, description: str | None, groups: tuple[str, ...],
                     api_access: bool = False) -> UUID: ...

    async def update(self, collection_id: UUID, name: str, description: str | None,
                     groups: tuple[str, ...], api_access: bool | None = None) -> None: ...

    async def delete(self, collection_id: UUID) -> None: ...


class DocumentRepository(Protocol):
    async def list(self, collection_id: UUID) -> list[Document]: ...

    async def get(self, document_id: UUID) -> Document | None: ...

    async def get_by_filename(self, collection_id: UUID, filename: str, *, lock: bool = False) -> Document | None: ...

    async def count_in_collection(self, collection_id: UUID) -> int: ...

    async def create(self, document_id: UUID, collection_id: UUID, filename: str, mime_type: str, object_key: str,
                     size_bytes: int, sha256: str, uploaded_by: UUID | None) -> None: ...

    async def new_version(self, document_id: UUID, expected_version: int, mime_type: str, object_key: str,
                          size_bytes: int, sha256: str, uploaded_by: UUID | None) -> None: ...

    async def delete(self, document_id: UUID) -> None: ...

    async def sections(self, document_id: UUID, groups: tuple[str, ...] | None,
                       limit: int) -> list[DocumentSection]:
        """Aramadaki (etkin) parçalar sırayla. groups None → grup süzmesi yok (yönetici); en çok `limit`."""
        ...


class KnowledgeTables(Protocol):
    collections: CollectionRepository
    documents: DocumentRepository


# (açık transaction, kiracı) → KnowledgeTables. Transaction çağıranın veritabanı oturumudur.
KnowledgeTablesFor = Callable[[Any, UUID], KnowledgeTables]


# --- Servis sözleşmeleri (portal router'ları ve genel API çağırır) ---------------------------------------------


class Collections(Protocol):
    """member yalnızca görebildiğini görür; görmediği → 404 (varlık sızmaz)."""

    async def list(self, actor: Principal) -> list[Collection]: ...

    async def get(self, actor: Principal, collection_id: UUID) -> Collection: ...

    async def create(self, actor: Principal, name: str, description: str | None, groups: list[str],
                     api_access: bool = False) -> Collection: ...

    async def update(self, actor: Principal, collection_id: UUID, name: str | None, description: str | None,
                     groups: list[str] | None, *, description_set: bool, api_access: bool | None = None) -> Collection:
        ...

    async def delete(self, actor: Principal, collection_id: UUID) -> None: ...


class Documents(Protocol):
    async def list(self, actor: Principal, collection_id: UUID) -> list[ListedDocument]: ...

    async def upload_ceiling(self, actor: Principal) -> int:
        """Kurumun `document_max_bytes`'ı: gövde okunmadan önceki üst sınır (router, M5)."""
        ...

    async def upload(self, actor: Principal, collection_id: UUID, raw_filename: str | None, file: BinaryIO,
                     size: int, idempotency_key: str | None) -> UploadResult: ...

    async def content(self, actor: Principal, document_id: UUID) -> DocumentContent: ...

    async def delete(self, actor: Principal, document_id: UUID) -> None: ...


class CollectionSearch(Protocol):
    """Koleksiyonda arama denemesi: asistanın bu koleksiyondan neyi bulacağını gösterir."""

    async def search(self, actor: Principal, collection_id: UUID, query: str, top_k: int) -> list[SearchHit]: ...


class CollectionListing(Protocol):
    """Aynı işlemde kiracının koleksiyonları (M6 K3): platform, erişim listesinde adı geçen grubun silinmesini engeller
    (YT2 K8). Portalın kiracı işleminde `uow.collections` sağlar."""

    async def list(self) -> list[Collection]: ...


class CollectionLookup(Protocol):
    """Aynı işlemde koleksiyon (M6 K3): başka modülün hedefi / bağı var mı (studio, conversations)."""

    async def get(self, collection_id: UUID) -> Collection | None: ...
