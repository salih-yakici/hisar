"""knowledge sözleşmesi — iş, olay, okuma sözleşmesi, tablolar ve servis sözleşmeleri."""
from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, BinaryIO, ClassVar, Protocol
from uuid import UUID

from hisar_core.identity import Principal
from hisar_core.jobs import Job
from hisar_core.processes import INGEST_APP
from hisar_core.ratelimit import PER_MINUTE, RateBucket
from hisar_core.resource_access import GroupReferences
from modules.knowledge.contract.records import (
    Collection,
    Document,
    DocumentContent,
    DocumentSection,
    ListedDocument,
    SearchHit,
    UploadResult,
)

# --- İndeksleme işi (ANAYASA §5, §8; H17): portal-api kuyruğa koyar, ingest-worker yürütür ----------------------
# İş kimliği deterministik: aynı sürüm iki kez kuyruğa girmez. Kuyruk kiracı başına bölümlü: bir kurumun toplu
# yüklemesi diğerlerini bekletmez.
INGEST_QUEUE = "knowledge.ingest"
INGEST_WORKFLOW = "knowledge.ingest"
INGEST_CLASS = "knowledge.ingest"           # DBOS sınıf adı (ADR-096)
WORKFLOW_CLASSES: Mapping[str, str] = {INGEST_WORKFLOW: INGEST_CLASS}
# Kurumun dakikalık arama kovası (portal ve genel RAG API'si paylaşır)
SEARCH_BUCKET = RateBucket("search", PER_MINUTE, "search_per_minute")


def ingest_job_id(document_id: UUID, version: int) -> str:
    return f"ingest:{document_id}:{version}"


def ingest_job(tenant_id: UUID, document_id: UUID, version: int) -> Job:
    return Job(app=INGEST_APP, queue=INGEST_QUEUE, workflow=INGEST_WORKFLOW,
               job_id=ingest_job_id(document_id, version), args=(tenant_id, document_id, version),
               partition=str(tenant_id))


# --- Dosyadan düz metin (ADR-038: sohbet eki; conversations kullanır) ------------------------------------------


class DocumentUnreadableError(Exception):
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
        """Hata: DocumentUnreadableError."""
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
        """Hazır dokümanların etkin parçalarından pasajlar. Uygun düz metin (en az `min_chars` karakter, tablo ya da
        `Dipnot: ` ile başlamayan) varsa yalnızca o, rastgele. Hiç yoksa öteki parçalar (tablo, dipnotlu metin, kısa
        parça): `min_chars`'ı karşılayanlar rastgele önce, kısalar uzundan kısaya; yalnızca bu durumda `min_chars`
        alt sınır değil tercih sınırıdır ve daha kısa pasaj dönebilir.
        Grup süzgeci yok — yalnızca owner/admin işlemi (değerlendirme sorusu önerisi) çağırır."""
        ...


# --- Tablolar: portalın kiracı işlemine bağlanır (SQL modülde) ---------------------------------------------------


class CollectionRepository(Protocol):
    async def ids(self) -> set[UUID]:
        """Tutarlılık göstergesi (HS): kiracının koleksiyon kimlikleri."""
        ...

    async def list(self) -> list[Collection]: ...

    async def get(self, collection_id: UUID) -> Collection | None: ...

    async def count(self) -> int: ...

    async def create(self, name: str, description: str | None, groups: tuple[str, ...],
                     *, api_access: bool = False, view: tuple[str, ...] = (), edit: tuple[str, ...] = (),
                     delete: tuple[str, ...] = ()) -> UUID: ...

    async def update(self, collection_id: UUID, name: str, description: str | None,
                     groups: tuple[str, ...], *, api_access: bool | None = None,
                     view: tuple[str, ...] | None = None, edit: tuple[str, ...] | None = None,
                     delete: tuple[str, ...] | None = None) -> None:
        """Kademe None → değişmez. Parça ACL'i (`acl_groups`) aynı işlemde yenilenir."""
        ...

    async def set_archived(self, collection_id: UUID, actor: str | None) -> None: ...

    async def delete(self, collection_id: UUID) -> None: ...


class DocumentRepository(Protocol):
    async def list(self, collection_id: UUID) -> list[Document]:
        """Silinenler hariç."""
        ...

    async def trash(self, collection_id: UUID) -> list[Document]: ...

    async def get(self, document_id: UUID) -> Document | None: ...

    async def get_by_filename(self, collection_id: UUID, filename: str, *, lock: bool = False) -> Document | None: ...

    async def count_in_collection(self, collection_id: UUID) -> int: ...

    async def create(self, document_id: UUID, collection_id: UUID, filename: str, mime_type: str, object_key: str,
                     size_bytes: int, sha256: str, uploaded_by: UUID | None) -> None: ...

    async def new_version(self, document_id: UUID, expected_version: int, mime_type: str, object_key: str,
                          size_bytes: int, sha256: str, uploaded_by: UUID | None) -> None: ...

    async def soft_delete(self, document_id: UUID, actor: str) -> None:
        """Silinenler'e; parçalar aynı işlemde aramadan çıkar."""
        ...

    async def restore(self, document_id: UUID) -> None:
        """Silinenler'den geri; yalnızca güncel sürümün parçaları yeniden aranır."""
        ...

    async def delete(self, document_id: UUID) -> None: ...

    async def sections(self, document_id: UUID, groups: tuple[str, ...] | None,
                       limit: int) -> list[DocumentSection]:
        """Aramadaki (etkin) parçalar sırayla. groups None → grup süzmesi yok (yönetici); en çok `limit`."""
        ...


class KnowledgeTables(Protocol):
    collections: CollectionRepository
    documents: DocumentRepository
    group_refs: GroupReferences             # YT3 K6: grup silmede sayım ve temizlik (platform aynı işlemde)


# (açık transaction, kiracı) → KnowledgeTables. Transaction çağıranın veritabanı oturumudur.
KnowledgeTablesFor = Callable[[Any, UUID], KnowledgeTables]


# --- Servis sözleşmeleri (portal router'ları ve genel API çağırır) ---------------------------------------------


@dataclass(frozen=True)
class LevelGroups:
    """Görür / düzenler / siler grupları (YT3); None → değişmez."""
    view: list[str] | None = None
    edit: list[str] | None = None
    delete: list[str] | None = None


class Collections(Protocol):
    """member yalnızca görebildiğini görür; görmediği → 404 (varlık sızmaz)."""

    async def list(self, actor: Principal) -> list[Collection]: ...

    async def get(self, actor: Principal, collection_id: UUID) -> Collection: ...

    async def create(self, actor: Principal, name: str, description: str | None, groups: list[str],
                     *, api_access: bool = False, levels: LevelGroups | None = None) -> Collection: ...

    async def update(self, actor: Principal, collection_id: UUID, name: str | None, description: str | None,
                     groups: list[str] | None, *, description_set: bool, api_access: bool | None = None,
                     levels: LevelGroups | None = None) -> Collection:
        """Ad / açıklama `düzenler`; kademe grupları ve genel API yalnızca modül izni (değişiyorsa)."""
        ...


@dataclass(frozen=True)
class CollectionImpact:
    """Arşivlemeden / kalıcı silmeden önce gösterilen etki (YT3 K12 b). Son 30 gün arama sayısı tutulmuyor
    (arama kaydı yok); `searches_30d` bu yüzden None."""
    assistants: tuple[str, ...]          # bağlı asistanlar (taslak, yayın ya da test sürümü)
    documents: int
    busy_documents: int                  # alım süren (pending / processing): arşivi ve kalıcı silmeyi engeller
    trashed_documents: int
    searches_30d: int | None = None


class CollectionArchiving(Protocol):
    """Koleksiyon arşivi (asistan arşivinin eşi, AR): arşiv / arşivden çıkarma `düzenler`; kalıcı silme yalnızca
    arşivden, `knowledge.collections.delete` ya da `siler` kademesiyle (kaynak düzeyinde ve kurumda dört göz açıksa
    onaya düşer, `resource_delete`)."""

    async def impact(self, actor: Principal, collection_id: UUID) -> CollectionImpact: ...

    async def archive(self, actor: Principal, collection_id: UUID) -> None: ...

    async def unarchive(self, actor: Principal, collection_id: UUID) -> None: ...

    async def delete(self, actor: Principal, collection_id: UUID, approved: Any = None) -> None:
        """`approved`: onaylanmış değişiklik isteği (platform `ChangeRequest`); onaylayanın yetkisiyle uygulanır."""
        ...


class Documents(Protocol):
    async def list(self, actor: Principal, collection_id: UUID) -> list[ListedDocument]: ...

    async def upload_ceiling(self, actor: Principal) -> int:
        """Kurumun `document_max_bytes`'ı: gövde okunmadan önceki üst sınır (router, M5)."""
        ...

    async def upload(self, actor: Principal, collection_id: UUID, raw_filename: str | None, file: BinaryIO,
                     size: int, idempotency_key: str | None) -> UploadResult: ...

    async def content(self, actor: Principal, document_id: UUID) -> DocumentContent: ...

    async def delete(self, actor: Principal, document_id: UUID, *, purge: bool = False) -> None:
        """Varsayılan Silinenler'e (`düzenler`, geri alınır); `purge` hemen kalıcı (KVKK, yalnızca
        `knowledge.collections.delete`)."""
        ...

    async def trash(self, actor: Principal, collection_id: UUID) -> tuple[list[Document], int]:
        """Silinenler ve bekleme süresi (`deleted_retention_days`)."""
        ...

    async def restore(self, actor: Principal, document_id: UUID) -> Document: ...


class CollectionSearch(Protocol):
    """Koleksiyonda arama denemesi: asistanın bu koleksiyondan neyi bulacağını gösterir."""

    async def search(self, actor: Principal, collection_id: UUID, query: str, top_k: int) -> list[SearchHit]: ...


class SearchGateway(Protocol):
    """rag-service (docs/03): portalın arama denemesi ve harness'in `search_documents` aracı (DZ4 adım 8; tek HTTP
    istemcisi `adapters/rag_client.py`). Kurum ve gruplar karşı tarafta `caller_key`'den çözülür (SG F0); anahtar o
    grup kümesiyle basılmış olmalı."""

    async def search(self, collection_ids: Sequence[UUID], query: str, top_k: int, caller_key: str,
                     org_token: str | None = None) -> list[SearchHit]:
        """Sorgu gömmesi `caller_key` ile (harcama kuruma, ADR-009). `org_token` verilirse kurum belirteci açıkça
        (harness arka plan koşusu), yoksa istek bağlamındaki belirteç gider (SG F2). Geçersiz arama metni
        AppError(validation_error, 422); ulaşılamazsa AppError(search_unavailable, 502)."""
        ...


class CollectionLookup(Protocol):
    """Aynı işlemde koleksiyon (M6 K3): başka modülün hedefi / bağı var mı (studio, conversations)."""

    async def get(self, collection_id: UUID) -> Collection | None: ...
