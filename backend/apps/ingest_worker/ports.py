"""ingest-worker'ın dış bağımlılıkları (ANAYASA §4). Servisler yalnızca bunları bilir."""
from __future__ import annotations

from hisar_core.jobs import Subscription
from modules.conversations.contract import ThreadDeleted
from modules.inference.contract import EmbeddingUnavailable  # noqa: F401 — port sözleşmesinin parçası
from modules.platform.contract import TenantDirectory, TenantLimits  # noqa: F401 — platform sözleşmesi (HS)

# Konuşma saklaması API thread'ini silince olay (H20 adım 8c); tüketici harness (runs-worker). apps.agent_service.ports
# THREAD_EVENT_SUBSCRIPTIONS ile aynı (servisler birbirini import etmez; eşitlik testte)
THREAD_EVENT_SUBSCRIPTIONS = (
    Subscription(ThreadDeleted.NAME, "hisar-runs", "harness-events", "harness.on_thread_deleted"),
)


