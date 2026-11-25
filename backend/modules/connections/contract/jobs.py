"""connections iş akışları (ANAYASA §5, ADR-096): LiteLLM takım izni ve bağlantı açma saga'sının iş akışı, kuyruk
ve sınıf adları; işler veriyle aynı transaction'da kuyruğa girer (`hisar_core.jobs.Jobs`)."""
from __future__ import annotations

from collections.abc import Mapping
from uuid import UUID

from hisar_core.jobs import Job
from hisar_core.processes import PORTAL_APP

# --- LiteLLM takım izni (M3 adım 5): bağlantı değişikliğiyle aynı transaction'da kuyruğa, portal-api'nin DBOS işçisi
# kurumun güncel onaylı bağlantılarından izni yazar (idempotent; kurum başına sıralı, yanıt yoksa yeniden dener).
TEAM_SYNC_APP = PORTAL_APP
TEAM_SYNC_QUEUE, TEAM_SYNC_WORKFLOW = "connections.team", "connections.sync_team"
ON_USER_REMOVED = "connections.on_user_removed"       # platform.user_removed tüketicisi (ADR-072)
# Bağlantı açma saga'sı (DZ3 A3, ANAYASA §5): satırla aynı transaction'da kuyruğa; iş kimliği bağlantı kimliğinden
# (aynı bağlantı iki kez açılmaz), kurum başına sıralı (takım izniyle aynı kuyruk).
PROVISION_WORKFLOW = "connections.provision"


def team_sync_job(tenant_id: UUID, change_id: str) -> Job:
    """`change_id`: değişikliğin kimliği (her değişiklik ayrı iş; hepsi o anki güncel durumu yazar)."""
    return Job(TEAM_SYNC_APP, TEAM_SYNC_QUEUE, TEAM_SYNC_WORKFLOW, f"team-sync:{tenant_id}:{change_id}", (tenant_id,),
               partition=str(tenant_id))


def provision_job(tenant_id: UUID, connection_id: UUID) -> Job:
    return Job(TEAM_SYNC_APP, TEAM_SYNC_QUEUE, PROVISION_WORKFLOW, provision_job_id(connection_id),
               (str(tenant_id), str(connection_id)), partition=str(tenant_id))


def provision_job_id(connection_id: UUID) -> str:
    return f"provision:{connection_id}"


# İş akışı sınıfları (ADR-096): DBOS sınıf adı; üretici istemci iş akışı adını bununla sınıfa ve örneğe çözer
TEAM_CLASS = "connections.team"
PROVISION_CLASS = "connections.provision"
EVENTS_CLASS = "connections.events"
WORKFLOW_CLASSES: Mapping[str, str] = {TEAM_SYNC_WORKFLOW: TEAM_CLASS, PROVISION_WORKFLOW: PROVISION_CLASS,
                                       ON_USER_REMOVED: EVENTS_CLASS}
