"""portal-api bağlaması — harness (webhook, dosya indirme, kişinin tercihleri) (M6 adım 6): servislerin somut kurulumu.
Altyapı sağlayıcıları `apps/portal_api/dependencies.py`'de."""
from fastapi import Depends

from apps.portal_api.config import get_portal_settings
from apps.portal_api.dependencies import get_sandbox_files, get_scope
from apps.shared.wiring.catalog import assistant_reasoning, get_model_catalog
from apps.shared.wiring.transaction import PgTenantScope
from hisar_core.crypto import make_crypto
from modules.harness.services.chat_preferences import ChatPreferences
from modules.harness.services.files import FilesService
from modules.harness.services.memory import MemoryService
from modules.harness.services.webhooks import WebhooksService
from modules.inference.contract import ModelCatalog
from modules.sandbox.contract import SandboxFiles


def get_memory_service(scope: PgTenantScope = Depends(get_scope)) -> MemoryService:
    return MemoryService(scope)


def get_chat_preferences(scope: PgTenantScope = Depends(get_scope),
                         catalog: ModelCatalog = Depends(get_model_catalog)) -> ChatPreferences:
    """Kişinin genel sohbet tercihi (GDS); seviye genel sohbetin rolünün modelinin yeteneğiyle denetlenir (RE)."""
    return ChatPreferences(scope, assistant_reasoning(catalog))


def get_webhooks_service(scope: PgTenantScope = Depends(get_scope)) -> WebhooksService:
    return WebhooksService(scope, get_portal_settings().mcp_dev_host_set, make_crypto("webhook", None))


def get_files_service(scope: PgTenantScope = Depends(get_scope),
                      files: SandboxFiles | None = Depends(get_sandbox_files)) -> FilesService:
    return FilesService(scope, files)
