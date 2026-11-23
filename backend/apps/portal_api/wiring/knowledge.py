"""portal-api bağlaması — knowledge (M6 adım 6): servislerin somut kurulumu. Altyapı sağlayıcıları
`apps/portal_api/dependencies.py`'de."""
from fastapi import Depends

from apps.portal_api.adapters.portal_search_keys import PortalSearchKeys
from apps.portal_api.adapters.studio_collection_usage import StudioCollectionUsage
from apps.portal_api.config import get_portal_settings
from apps.portal_api.dependencies import (
    get_call_keys,
    get_ingest_queue,
    get_object_store,
    get_rate_limiter,
    get_scope,
    get_search_gateway,
)
from apps.portal_api.wiring.transaction import PgTenantScope
from modules.knowledge.contract import SearchGateway
from modules.knowledge.ports import IngestQueue, RawDocuments
from modules.knowledge.services.collection_archive import CollectionArchive
from modules.knowledge.services.collection_search import CollectionSearchService
from modules.knowledge.services.collections_service import CollectionsService
from modules.knowledge.services.documents_service import DocumentsService
from modules.platform.contract import CallKeys
from modules.platform.ports import (
    RateLimiter,
)


def get_collections_service(scope: PgTenantScope = Depends(get_scope)) -> CollectionsService:
    return CollectionsService(scope)


def get_collection_archive(
    scope: PgTenantScope = Depends(get_scope), store: RawDocuments = Depends(get_object_store)
) -> CollectionArchive:
    """Koleksiyon arşivi ve kalıcı silme (YT3 K12 b); bağlı asistanlar studio sözleşmesinden."""
    return CollectionArchive(scope, store, StudioCollectionUsage(scope))


def get_documents_service(
    scope: PgTenantScope = Depends(get_scope),
    store: RawDocuments = Depends(get_object_store),
    queue: IngestQueue = Depends(get_ingest_queue),
    limiter: RateLimiter = Depends(get_rate_limiter),
) -> DocumentsService:
    return DocumentsService(scope, store, queue, limiter, get_portal_settings().document_view_max_sections)


def get_search_service(
    scope: PgTenantScope = Depends(get_scope),
    gateway: SearchGateway = Depends(get_search_gateway),
    limiter: RateLimiter = Depends(get_rate_limiter),
    call_keys: CallKeys = Depends(get_call_keys),
) -> CollectionSearchService:
    return CollectionSearchService(scope, gateway, limiter, PortalSearchKeys(scope, call_keys))
