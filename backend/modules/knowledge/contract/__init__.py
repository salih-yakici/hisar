"""knowledge sözleşmesi (ANAYASA §2, B2; HS, M2): koleksiyon, doküman, arama.

M2: koleksiyon / doküman tipleri, erişim kuralları ve portalın kullandığı servis sözleşmeleri (`Collections`,
`Documents`, `CollectionSearch`) burada; uygulamaları modülün `services/`'inde. Portalın kiracı işlemine tablolar
`KnowledgeTablesFor` ile bağlanır (SQL modülün adaptörlerinde). Sözleşme paketi (studio gibi): alt dosyalar aynı
kurala tabidir; diğer modüller yalnızca `modules.knowledge.contract` import eder.

Olaylar FK yerine (HS adım 3, K2): tüketiciler kendi tablolarındaki bağı kendileri temizler (B1, B4).
Okuma sözleşmesi `Library`: harness'in koleksiyon ve dokümanları okuduğu tek yol (HS 4a); evaluation'ın soru
önerisi pasajları (H19).
"""
from modules.knowledge.contract.core import (  # noqa: F401
    INGEST_CLASS,
    INGEST_QUEUE,
    INGEST_WORKFLOW,
    SEARCH_BUCKET,
    WORKFLOW_CLASSES,
    CollectionArchiving,
    CollectionDeleted,
    CollectionImpact,
    CollectionLookup,
    CollectionRepository,
    Collections,
    CollectionSearch,
    DocumentInfo,
    DocumentReader,
    DocumentRepository,
    Documents,
    DocumentText,
    DocumentUnreadable,
    DocumentUnreadableError,
    KnowledgeTables,
    KnowledgeTablesFor,
    LevelGroups,
    Library,
    Passage,
    SearchGateway,
    ingest_job,
    ingest_job_id,
)
from modules.knowledge.contract.records import (  # noqa: F401
    FILENAME_MAX,
    MAX_COLLECTIONS,
    Collection,
    Document,
    DocumentContent,
    DocumentSection,
    DocumentStatus,
    ListedDocument,
    SearchHit,
    UploadResult,
    access_level,
    acl_groups,
    api_visible,
    audit_actor,
    can_change_access,
    can_view,
    clean_filename,
    is_manager,
    module_level,
    require_active,
    require_level,
    search_groups,
)
