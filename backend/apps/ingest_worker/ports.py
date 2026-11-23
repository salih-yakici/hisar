"""ingest-worker'ın dış bağımlılıkları (ANAYASA §4). Servisler yalnızca bunları bilir."""
from __future__ import annotations

from hisar_core.jobs import Subscription
from hisar_core.processes import RUNS_APP
from modules.conversations.contract import ThreadDeleted
from modules.harness.contract import HARNESS_EVENTS_QUEUE, ON_THREAD_DELETED
from modules.inference.contract import (
    EmbeddingUnavailableError as EmbeddingUnavailableError,  # port sözleşmesinin parçası
)
from modules.platform.contract import TenantDirectory as TenantDirectory  # platform sözleşmesi (HS)
from modules.platform.contract import TenantLimits as TenantLimits  # platform sözleşmesi (HS)

# Konuşma saklaması API thread'ini silince olay (H20 adım 8c); tüketici harness (runs-worker). modules.harness.ports
# THREAD_EVENT_SUBSCRIPTIONS ile aynı (servisler birbirini import etmez; eşitlik testte)
THREAD_EVENT_SUBSCRIPTIONS = (
    Subscription(ThreadDeleted.NAME, RUNS_APP, HARNESS_EVENTS_QUEUE, ON_THREAD_DELETED),
)


