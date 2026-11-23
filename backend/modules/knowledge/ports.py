"""knowledge modülünün dış bağımlılıkları (ANAYASA §4): arama (rag-service) ve alma hattı (ingest-worker).
Servisler yalnızca bunları bilir. `X as X` importları yeniden dışa aktarımdır: port sözleşmesinin parçası (inference) ve
platform sözleşmesi (HS)."""
from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from typing import BinaryIO, Protocol
from uuid import UUID

from hisar_core.identity import Principal
from hisar_core.jobs import Events, Jobs
from hisar_core.limits import Limit
from modules.inference.contract import EmbeddingUnavailableError as EmbeddingUnavailableError
from modules.knowledge.contract import CollectionRepository, DocumentRepository
from modules.knowledge.domain.chunking import Chunk
from modules.knowledge.domain.documents.blocks import ParsedDocument
from modules.knowledge.domain.documents.types import DocType
from modules.knowledge.domain.search import Hit, RankList, SearchQuery
from modules.platform.contract import Approvals, AuditLog, Idempotency
from modules.platform.contract import TenantDirectory as TenantDirectory
from modules.platform.contract import TenantLimits as TenantLimits


class DocumentParser(Protocol):
    """Tür → ayrıştırılmış belge (kayıt defteri `adapters/parsers`; dış kütüphaneler adaptörde, ANAYASA §4, §8).
    Hata `ParseError`."""

    def __call__(self, doc_type: DocType, data: bytes, /) -> ParsedDocument: ...


class QueryEmbedder(Protocol):
    async def embed_query(self, text: str, tenant_id: UUID) -> list[float]:
        """Hata: EmbeddingUnavailableError (inference sözleşmesi)."""
        ...


class VectorIndex(Protocol):
    """Parça indeksi (§15.6): arama ve yazma tek portta; çağıranın transaction'ında. Her çağrı kiracı, koleksiyon,
    is_active ve iki ACL (koleksiyon + parça) ile süzülür — uygulamanın tercihi değil, portun sözleşmesi
    (docs/06 › Filtreler)."""

    async def ranked(self, query: SearchQuery, vector: list[float] | None, per_list: int) -> dict[RankList, list[UUID]]:
        ...

    async def load(self, query: SearchQuery, chunk_ids: list[UUID]) -> dict[UUID, Hit]: ...

    async def replace(self, document_id: UUID, collection_id: UUID, version: int, acl_groups: Sequence[str],
                      chunks: list[Chunk], embeddings: list[list[float]], model: str, *, active: bool = True) -> None:
        """Dokümanın parçaları yeni sürümünkilerle değişir (aynı işlemde); `active=False` Silinenler'deki doküman."""
        ...

    async def count_active(self, exclude_document: UUID) -> int:
        """Kiracının etkin parça sayısı (kısıt: `chunks_per_tenant`), verilen doküman hariç."""
        ...

    async def set_acl(self, collection_id: UUID, groups: Sequence[str]) -> None: ...

    async def set_active(self, document_id: UUID, *, active: bool, version: int | None = None) -> None:
        """Silinenler: dokümanın parçaları aramadan çıkar / geri gelir (geri alırken yalnızca `version`)."""
        ...


IndexScope = Callable[[UUID], AbstractAsyncContextManager[VectorIndex]]


class Reranker(Protocol):
    async def rerank(self, text: str, hits: list[Hit], top_k: int) -> list[Hit]: ...


# --- Alma hattı (ingest-worker) ---------------------------------------------------------------------------------


@dataclass(frozen=True)
class LockedDocument:
    """İndeksin yazılacağı an: koleksiyonun parça ACL'i ve doküman Silinenler'de değil mi."""
    acl_groups: tuple[str, ...]
    active: bool


@dataclass(frozen=True)
class ClaimedDocument:
    id: UUID
    collection_id: UUID
    filename: str
    object_key: str
    version: int
    acl_groups: tuple[str, ...]
    attempts: int


class DocumentJobs(Protocol):
    """Tek kiracı bağlamında (RLS) doküman işleri."""

    async def claim(self, document_id: UUID, version: int) -> ClaimedDocument | None:
        """pending → processing (deneme +1). Sürüm eskiyse, satır yoksa veya başkası aldıysa None."""
        ...

    async def claimed(self, document_id: UUID, version: int) -> ClaimedDocument | None:
        """Bu sürüm processing'deyse onu döner (iş akışı sahiplendi); değilse None."""
        ...

    @property
    def index(self) -> VectorIndex:
        """Aynı transaction'daki parça indeksi."""
        ...

    async def lock_processing(self, doc: ClaimedDocument) -> LockedDocument | None:
        """Sürüm hâlâ processing'deyse satırı kilitler; parça ACL'i ve etkinlik (Silinenler'deyse parçalar aranmaz).
        Bu arada doküman kalıcı silindiyse veya sürüm değiştiyse None (iş sessizce biter)."""
        ...

    async def mark_ready(self, doc: ClaimedDocument, page_count: int | None, chunk_count: int) -> None: ...

    async def fail(self, document_id: UUID, version: int, code: str) -> None: ...

    async def existing(self, document_ids: list[UUID]) -> dict[UUID, tuple[int, str]]:
        """Var olanların (sürüm, durum) eşlemesi."""
        ...

    async def purge_deleted(self, retention_days: int) -> int:
        """Silinenler'de `retention_days`'ten uzun duranları kalıcı siler (parçalar aynı işlemde, denetim kaydıyla);
        ham dosyaları nesne süpürmesi toplar. Silinen sayısı."""
        ...


class TenantJobScope(Protocol):
    def __call__(self, tenant_id: UUID) -> AbstractAsyncContextManager[DocumentJobs]: ...


class ObjectStore(Protocol):
    async def read(self, key: str) -> bytes: ...

    async def document_objects(self, tenant_id: UUID) -> dict[UUID, tuple[UUID, list[str]]]:
        """Kiracının nesneleri: document_id → (collection_id, anahtarlar)."""
        ...

    async def delete(self, keys: list[str]) -> None: ...


class Embedder(Protocol):
    model: str

    async def embed(self, texts: list[str], tenant_id: UUID, document_id: UUID) -> list[list[float]]: ...


class LoadGauge(Protocol):
    async def queue_depth(self) -> int | None:
        """Model sunucusunun bekleyen istek sayısı; bilinmiyorsa None (yerelde Ollama)."""
        ...


# --- Portal yüzü: koleksiyon, doküman, arama denemesi (portal-api; M2 adım 4) ----------------------------------


class KnowledgeUnit(Protocol):
    """Kiracı bağlamlı tek transaction: knowledge tabloları + iş kuyruğu, olay, denetim, idempotency ve kısıt
    (platform sözleşmeleri). Bugün portalın kiracı işlemi bunu sağlar (aynı transaction)."""
    @property
    def collections(self) -> CollectionRepository: ...
    @property
    def documents(self) -> DocumentRepository: ...
    @property
    def jobs(self) -> Jobs: ...
    @property
    def events(self) -> Events: ...
    @property
    def audit(self) -> AuditLog: ...
    @property
    def idempotency(self) -> Idempotency: ...

    async def effective_limits(self) -> Mapping[Limit, int]: ...


KnowledgeScope = Callable[[UUID], AbstractAsyncContextManager[KnowledgeUnit]]


class ArchiveUnit(KnowledgeUnit, Protocol):
    """Koleksiyon arşivi ve kalıcı silme: kiracı işlemi + dört göz (platform onay sözleşmesi, ADR-052)."""
    @property
    def approvals(self) -> Approvals: ...


ArchiveScope = Callable[[UUID], AbstractAsyncContextManager[ArchiveUnit]]


class CollectionUsage(Protocol):
    """Koleksiyonu kullanan asistanlar (etki ekranı, denetim kaydı): bağ başka modülün tablosunda (studio); knowledge
    yalnızca bu portu bilir (B7), uygulaması bileşimde."""

    async def assistants(self, tenant_id: UUID, collection_id: UUID) -> tuple[str, ...]:
        """Taslağında ya da yayın / test sürümünde koleksiyonu bağlı asistanların adları."""
        ...


class RawDocuments(Protocol):
    """Ham dosyalar (nesne deposu, RustFS; veri binadan çıkmaz). Anahtarlar `domain/documents/keys`'ten."""

    async def put(self, key: str, file: BinaryIO, size: int, content_type: str) -> None: ...

    async def delete_prefix(self, prefix: str) -> int:
        """Önekin altındaki tüm nesneleri siler; silinen sayısı. İdempotent."""
        ...


class IngestQueue(Protocol):
    """İndeksleme kuyruğunun okuma tarafı. İş `unit.jobs` ile doküman satırıyla aynı transaction'da kuyruğa girer."""

    async def positions(self, jobs: list[tuple[UUID, int]]) -> dict[tuple[UUID, int], int]:
        """Bekleyen işlerin küresel sıradaki yeri (1 = sıradaki). Yalnızca sayı döner."""
        ...


class SearchKeys(Protocol):
    """Arama denemesinin anahtarı (M2 adım 5, K7a): kurumun kısa ömürlü çağrı anahtarı, kullanıcının grup kümesiyle
    (portal sohbetiyle aynı; platform `CallKeys`). Sistem anahtarı kullanılmaz."""

    async def key(self, actor: Principal, groups: tuple[str, ...]) -> str: ...


class RateLimiter(Protocol):
    async def hit(self, bucket: str, limit: int, window_s: int) -> bool:
        """Sayacı artırır; sınır içindeyse True."""
        ...
