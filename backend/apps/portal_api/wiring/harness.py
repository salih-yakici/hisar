"""portal-api bağlaması — harness (webhook ayarı, dosya indirme) (M6 adım 6): servislerin somut kurulumu.
Altyapı sağlayıcıları `apps/portal_api/dependencies.py`'de."""
from fastapi import Depends

from apps.portal_api.config import get_portal_settings
from apps.portal_api.dependencies import get_sandbox_files, get_scope
from apps.portal_api.wiring.transaction import PgTenantScope
from hisar_core.crypto import make_crypto
from modules.harness.services.files import FilesService
from modules.harness.services.memory import MemoryService
from modules.harness.services.webhooks import WebhooksService
from modules.sandbox.contract import SandboxFiles


def get_memory_service(scope: PgTenantScope = Depends(get_scope)) -> MemoryService:
    return MemoryService(scope)


def get_webhooks_service(scope: PgTenantScope = Depends(get_scope)) -> WebhooksService:
    return WebhooksService(scope, get_portal_settings().mcp_dev_host_set, make_crypto("webhook", None))


def get_files_service(scope: PgTenantScope = Depends(get_scope),
                      files: SandboxFiles | None = Depends(get_sandbox_files)) -> FilesService:
    return FilesService(scope, files)
