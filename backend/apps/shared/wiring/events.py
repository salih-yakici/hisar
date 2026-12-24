"""Modüller arası olaylar (HS adım 3, K2): abone listesi açık ve tek yerde (bileşim, M6); tüketiciler portal-api süreç
içi işçisinde. İş tanımları (H17): servis `uow.jobs.enqueue(...)` ile verisiyle aynı transaction'da kuyruğa koyar."""
from __future__ import annotations

from hisar_core.jobs import Subscription
from hisar_core.processes import PORTAL_APP, RUNS_APP
from modules.connections.contract import ON_USER_REMOVED as CONNECTIONS_ON_USER_REMOVED
from modules.conversations.contract import ON_ASSISTANT_DELETED as CONVERSATIONS_ON_ASSISTANT_DELETED
from modules.conversations.contract import ON_COLLECTION_DELETED as CONVERSATIONS_ON_COLLECTION_DELETED
from modules.conversations.contract import ON_USER_REMOVED as CONVERSATIONS_ON_USER_REMOVED
from modules.evaluation.contract import ON_ASSISTANT_DELETED as EVALUATION_ON_ASSISTANT_DELETED
from modules.harness.contract import (
    HARNESS_EVENTS_QUEUE,
    ON_ASSISTANT_SLUG_RETIRED,
    ON_INSTALLATION_REMOVED,
)
from modules.harness.contract import ON_TENANT_TIMEZONE_CHANGED as HARNESS_ON_TENANT_TIMEZONE_CHANGED
from modules.harness.contract import ON_USER_REMOVED as HARNESS_ON_USER_REMOVED
from modules.knowledge.contract import CollectionDeleted
from modules.marketplace.contract import InstallationRemoved
from modules.platform.contract import TenantTimezoneChanged, UserRemoved
from modules.studio.contract import ON_COLLECTION_DELETED as STUDIO_ON_COLLECTION_DELETED
from modules.studio.contract import AssistantDeleted, AssistantSlugRetired

EVENTS_QUEUE = "portal.events"          # portal-api süreç içi tüketicileri (K6: <süreç>.<iş>, ADR-096)
EVENT_SUBSCRIPTIONS = (
    Subscription(CollectionDeleted.NAME, PORTAL_APP, EVENTS_QUEUE, STUDIO_ON_COLLECTION_DELETED),
    Subscription(CollectionDeleted.NAME, PORTAL_APP, EVENTS_QUEUE, CONVERSATIONS_ON_COLLECTION_DELETED),
    Subscription(AssistantDeleted.NAME, PORTAL_APP, EVENTS_QUEUE, CONVERSATIONS_ON_ASSISTANT_DELETED),
    Subscription(AssistantDeleted.NAME, PORTAL_APP, EVENTS_QUEUE, EVALUATION_ON_ASSISTANT_DELETED),
    Subscription(UserRemoved.NAME, PORTAL_APP, EVENTS_QUEUE, CONNECTIONS_ON_USER_REMOVED),     # ADR-072
    Subscription(UserRemoved.NAME, PORTAL_APP, EVENTS_QUEUE, CONVERSATIONS_ON_USER_REMOVED),   # GR: resim öneki
    Subscription(UserRemoved.NAME, RUNS_APP, HARNESS_EVENTS_QUEUE, HARNESS_ON_USER_REMOVED),   # AM5: bellek
    Subscription(AssistantSlugRetired.NAME, RUNS_APP, HARNESS_EVENTS_QUEUE, ON_ASSISTANT_SLUG_RETIRED),
    # Kurulum kaldırma (MP adım 4b): tüketici harness, runs-worker'da
    Subscription(InstallationRemoved.NAME, RUNS_APP, HARNESS_EVENTS_QUEUE, ON_INSTALLATION_REMOVED),
    # Kurumun saat dilimi (DZ3 A5): görevlerin cron kayıtları portal-api'de (görev zamanlayıcısı orada)
    Subscription(TenantTimezoneChanged.NAME, PORTAL_APP, EVENTS_QUEUE, HARNESS_ON_TENANT_TIMEZONE_CHANGED),
)
