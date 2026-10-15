"""harness modülünün portal tarafındaki bağımlılıkları (M6): kurumun webhook ayarı ve üretilen dosya indirme; tablolar
harness sözleşmesinden (`HarnessTablesFor`), işlem portalın kiracı işlemi."""
from __future__ import annotations

from collections.abc import Callable, Mapping
from contextlib import AbstractAsyncContextManager
from typing import Protocol
from uuid import UUID

from hisar_core.jobs import Jobs
from hisar_core.limits import Limit
from modules.harness.contract import GeneratedFiles, WebhookSettings
from modules.platform.contract import AuditLog


class PortalHarnessUnit(Protocol):
    webhooks: WebhookSettings
    generated_files: GeneratedFiles
    audit: AuditLog
    jobs: Jobs

    async def effective_limits(self) -> Mapping[Limit, int]: ...


HarnessScope = Callable[[UUID], AbstractAsyncContextManager[PortalHarnessUnit]]
