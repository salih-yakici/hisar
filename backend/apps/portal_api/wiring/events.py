"""Modüller arası olaylar (HS adım 3, K2): abone listesi açık ve tek yerde (bileşim, M6); tüketiciler portal-api süreç
içi işçisinde. İş tanımları (H17): servis `uow.jobs.enqueue(...)` ile verisiyle aynı transaction'da kuyruğa koyar."""
from __future__ import annotations

from hisar_core.jobs import Subscription
from modules.connections.contract import ON_USER_REMOVED as CONNECTIONS_ON_USER_REMOVED
from modules.conversations.contract import ON_ASSISTANT_DELETED as CONVERSATIONS_ON_ASSISTANT_DELETED
from modules.conversations.contract import ON_COLLECTION_DELETED as CONVERSATIONS_ON_COLLECTION_DELETED
from modules.evaluation.contract import ON_ASSISTANT_DELETED as EVALUATION_ON_ASSISTANT_DELETED
from modules.harness.contract import ON_TENANT_TIMEZONE_CHANGED as HARNESS_ON_TENANT_TIMEZONE_CHANGED
from modules.knowledge.contract import CollectionDeleted
from modules.marketplace.contract import InstallationRemoved
from modules.platform.contract import TenantTimezoneChanged, UserRemoved
from modules.studio.contract import ON_COLLECTION_DELETED as STUDIO_ON_COLLECTION_DELETED
from modules.studio.contract import AssistantDeleted, AssistantSlugRetired

PORTAL_APP = "hisar-portal"                    # portal-api süreç içi işçisi (DBOS)
EVENTS_QUEUE = "events"
EVENT_SUBSCRIPTIONS = (
    Subscription(CollectionDeleted.NAME, PORTAL_APP, EVENTS_QUEUE, STUDIO_ON_COLLECTION_DELETED),
    Subscription(CollectionDeleted.NAME, PORTAL_APP, EVENTS_QUEUE, CONVERSATIONS_ON_COLLECTION_DELETED),
    Subscription(AssistantDeleted.NAME, PORTAL_APP, EVENTS_QUEUE, CONVERSATIONS_ON_ASSISTANT_DELETED),
    Subscription(AssistantDeleted.NAME, PORTAL_APP, EVENTS_QUEUE, EVALUATION_ON_ASSISTANT_DELETED),
    Subscription(UserRemoved.NAME, PORTAL_APP, EVENTS_QUEUE, CONNECTIONS_ON_USER_REMOVED),     # ADR-072
    Subscription(UserRemoved.NAME, "hisar-runs", "harness-events", "harness.on_user_removed"),   # AM5: bellek
    Subscription(AssistantSlugRetired.NAME, "hisar-runs", "harness-events", "harness.on_assistant_slug_retired"),
    # Kurulum kaldırma (MP adım 4b): tüketici harness, runs-worker'da (modules.harness.ports ile aynı adlar)
    Subscription(InstallationRemoved.NAME, "hisar-runs", "harness-events", "harness.on_installation_removed"),
    # Kurumun saat dilimi (DZ3 A5): görevlerin cron kayıtları portal-api'de (görev zamanlayıcısı orada)
    Subscription(TenantTimezoneChanged.NAME, PORTAL_APP, EVENTS_QUEUE, HARNESS_ON_TENANT_TIMEZONE_CHANGED),
)
