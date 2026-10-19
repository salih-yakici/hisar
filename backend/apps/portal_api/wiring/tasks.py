"""portal-api bağlaması — otonom görevler (OT O1, ADR-073): yönetim servisi (istek) ve zamanlanmış iş akışının
tetikleyicisi (süreç içi DBOS işçisi). Görev anahtarı platformun `CallKeys`'i (ana anahtar yalnızca burada); koşu
agent-service'in `/v1/runs` ucuyla."""
from fastapi import Depends

from apps.portal_api.config import get_portal_settings
from apps.portal_api.dependencies import get_model_catalog, get_scope, get_task_scheduler, tenant_scope
from apps.portal_api.wiring.transaction import PgTenantScope
from hisar_core.ratelimit import RedisRateLimiter
from modules.harness.adapters.dbos_task_scheduler import DbosTaskScheduler
from modules.harness.adapters.http_task_runs import HttpTaskRuns
from modules.harness.ports import TaskScheduler
from modules.harness.services.tasks import TaskFire, TaskService
from modules.platform.adapters.call_keys import PlatformCallKeys
from modules.platform.adapters.litellm_admin import LiteLLMAdmin
from modules.platform.adapters.redis_call_keys import RedisChatKeyStore


def get_task_service(scope: PgTenantScope = Depends(get_scope),
                     scheduler: TaskScheduler = Depends(get_task_scheduler)) -> TaskService:
    return TaskService(scope, scheduler)


def build_task_fire(state) -> TaskFire:
    s = get_portal_settings()
    issuer = LiteLLMAdmin(state.http, base_url=s.litellm_base_url, master_key=s.litellm_master_key or "",
                          models=get_model_catalog())
    keys = PlatformCallKeys(issuer, RedisChatKeyStore(state.redis), RedisRateLimiter(state.redis))
    return TaskFire(tenant_scope(state), DbosTaskScheduler(state.jobs_client), keys.task_key,
                    HttpTaskRuns(state.agent_http))
