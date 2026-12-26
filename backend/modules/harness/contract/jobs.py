"""harness sözleşmesi — iş akışı ve kuyruk adları (otonom görev, arka plan koşusu, harness olayları, webhook teslimi)
ve iş akışı → DBOS sınıfı eşlemesi (ADR-096)."""
from __future__ import annotations

from collections.abc import Mapping
from uuid import UUID

from hisar_core.jobs import Job
from hisar_core.processes import PORTAL_APP, WEBHOOK_APP

# --- Otonom görevler (OT O1): zamanlanmış iş akışı portal-api'de (görev anahtarını yalnızca o basar) ---------
TASK_APP = PORTAL_APP
TASK_QUEUE, TASK_WORKFLOW, TASKS_CLASS = "harness.tasks", "harness.run_task", "harness.tasks"  # run_task sınıfsız
ON_TENANT_TIMEZONE_CHANGED = "harness.on_tenant_timezone_changed"   # platform olayı: cron kayıtları (DZ3 A5)
TASK_ONCE_WORKFLOW = "harness.run_task_once"     # tek seferlik tetik (Uygula, olay; OT O2): argümanlar yalnızca kimlik
TASK_RESUME_WORKFLOW = "harness.resume_task"     # ikinci onay geldi: görevin koşusu sürer (KK-B, CY2 K6)

# --- Arka plan koşusu ve harness olayları (H20 adım 7b, 8c; AM5; MP adım 4b): runs-worker (`processes.RUNS_APP`) ----
RUNS_QUEUE, RUN_WORKFLOW, RUNS_CLASS = "harness.runs", "harness.run_background", "harness.runs"
HARNESS_EVENTS_QUEUE = EVENTS_CLASS = "harness.events"
ON_THREAD_DELETED = "harness.on_thread_deleted"                 # conversations.thread_deleted tüketicisi
ON_USER_REMOVED = "harness.on_user_removed"                     # AM5: üyenin kişisel belleği silinir
ON_ASSISTANT_SLUG_RETIRED = "harness.on_assistant_slug_retired"  # AM5: silinen asistanın belleği
ON_INSTALLATION_REMOVED = "harness.on_installation_removed"     # MP adım 4b; yayımcı portal-api (EVENT_SUBSCRIPTIONS)



# --- Webhook teslimi (ADR-048): iş agent-service'in webhook-worker'ında; portalın "deneme" teslimi bu işi kuyruğa koyar
WEBHOOK_QUEUE, WEBHOOK_WORKFLOW, WEBHOOK_CLASS = "harness.webhook", "harness.deliver_webhook", "harness.webhook"
ON_CALL_OUTCOME = "harness.on_call_outcome"     # voice.call_outcome_recorded tüketicisi (ADR-100); webhook-worker'da


def webhook_job(tenant_id: UUID, delivery_id: UUID) -> Job:
    return Job(WEBHOOK_APP, WEBHOOK_QUEUE, WEBHOOK_WORKFLOW, f"wh:{delivery_id}", (tenant_id, delivery_id))


# --- İş akışı → DBOS sınıfı (ADR-096; *_CLASS kuyruk adlarının yanında): üretici istemci sınıfa ve örneğe çözer ---
WORKFLOW_CLASSES: Mapping[str, str] = {
    TASK_ONCE_WORKFLOW: TASKS_CLASS, TASK_RESUME_WORKFLOW: TASKS_CLASS, ON_TENANT_TIMEZONE_CHANGED: TASKS_CLASS,
    RUN_WORKFLOW: RUNS_CLASS,
    WEBHOOK_WORKFLOW: WEBHOOK_CLASS, ON_CALL_OUTCOME: WEBHOOK_CLASS, ON_THREAD_DELETED: EVENTS_CLASS,
    ON_USER_REMOVED: EVENTS_CLASS,
    ON_ASSISTANT_SLUG_RETIRED: EVENTS_CLASS, ON_INSTALLATION_REMOVED: EVENTS_CLASS}

