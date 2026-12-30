"""portal-api bağlaması — otonom görevler (OT O1, ADR-073): yönetim servisi (istek) ve zamanlanmış iş akışının
tetikleyicisi (süreç içi DBOS işçisi). Görev anahtarı platformun `CallKeys`'i (ana anahtar yalnızca burada); koşu
agent-service'in `/v1/runs` ucuyla."""
from collections.abc import Awaitable, Callable
from typing import Any
from uuid import UUID

from fastapi import Depends, Request

from apps.portal_api.config import get_portal_settings
from apps.portal_api.dependencies import (
    get_api_secret_box,
    get_call_keys,
    get_rate_limiter,
    get_scope,
    get_task_runs,
    get_task_scheduler,
)
from apps.shared.wiring.catalog import get_model_catalog
from apps.shared.wiring.transaction import AppState, PgTenantScope, tenant_scope
from hisar_core.crypto import Crypto, make_crypto
from hisar_core.ratelimit import RedisRateLimiter
from modules.harness.adapters.dbos_task_scheduler import DbosTaskScheduler
from modules.harness.adapters.http_task_runs import HttpTaskRuns
from modules.harness.adapters.tenant_checkpointers import TenantCheckpointers
from modules.harness.domain.task_limits import TOOL_GROUPS, USAGE_GROUPS, WEB_GROUPS, WEB_PLATFORM
from modules.harness.ports import TaskRunStarter, TaskScheduler
from modules.harness.services.action_approvals import ActionApprovalsService
from modules.harness.services.run_detail_settings import RunDetailSettingsService
from modules.harness.services.task_autonomy import TaskAutonomyService
from modules.harness.services.task_fire import TaskFire
from modules.harness.services.task_limits import TaskLimitsService
from modules.harness.services.task_transcript import live_steps
from modules.harness.services.task_triggers import TaskTriggers
from modules.harness.services.tasks import TaskService
from modules.harness.services.web_search_settings import WebSearchSettingsService
from modules.platform.adapters.call_keys import CallKeysAdapter
from modules.platform.adapters.litellm_admin import LiteLLMAdmin
from modules.platform.adapters.redis_call_keys import RedisChatKeyStore
from modules.platform.contract import CallKeys
from modules.platform.ports import RateLimiter


def get_task_service(request: Request, scope: PgTenantScope = Depends(get_scope),
                     scheduler: TaskScheduler = Depends(get_task_scheduler),
                     keys: CallKeys = Depends(get_call_keys),
                     runs: TaskRunStarter = Depends(get_task_runs)) -> TaskService:
    checkpointers: TenantCheckpointers | None = getattr(request.app.state, "checkpointers", None)
    return TaskService(scope, scheduler, keys.task_key, runs,
                       _live_steps(checkpointers) if checkpointers is not None else None)


def _live_steps(checkpointers: TenantCheckpointers) -> Callable[[UUID, str], Awaitable[list[dict[str, Any]]]]:
    async def steps(tenant_id: UUID, thread: str) -> list[dict[str, Any]]:
        return await live_steps(await checkpointers(tenant_id), thread)
    return steps


def get_action_approvals(scope: PgTenantScope = Depends(get_scope)) -> ActionApprovalsService:
    """Asistan işlemine dört göz (KK-B): istek, durum, ikinci onay."""
    return ActionApprovalsService(scope)


def get_task_autonomy(scope: PgTenantScope = Depends(get_scope)) -> TaskAutonomyService:
    """Kademe 3 (OT O3): kapı, dört göz isteği, onaylanınca uygulama."""
    return TaskAutonomyService(scope)


def get_task_limits(scope: PgTenantScope = Depends(get_scope)) -> TaskLimitsService:
    """Kurumun görev ayarları (OT O4 §10)."""
    return TaskLimitsService(scope)


def get_usage_limits(scope: PgTenantScope = Depends(get_scope)) -> TaskLimitsService:
    """Kişi başına aylık bütçe (KK): görev ayarlarıyla aynı mekanizma, kendi kısıtları."""
    return TaskLimitsService(scope, USAGE_GROUPS, (), count_autonomous=False)


def get_tool_limits(scope: PgTenantScope = Depends(get_scope)) -> TaskLimitsService:
    """Kurumun araç sınırları (DYS): görev ayarlarıyla aynı mekanizma, kendi kısıtları."""
    return TaskLimitsService(scope, TOOL_GROUPS, (), count_autonomous=False)


def get_web_search_settings(scope: PgTenantScope = Depends(get_scope)) -> WebSearchSettingsService:
    """Kurumun web araması ayarı (WA, ADR-107): aynı mekanizma, kendi kısıtları; aylık sınır yalnızca görünür."""
    return WebSearchSettingsService(TaskLimitsService(scope, WEB_GROUPS, WEB_PLATFORM, count_autonomous=False))


def get_run_detail_settings(scope: PgTenantScope = Depends(get_scope)) -> RunDetailSettingsService:
    """Kurumun koşu ayrıntısı ayarı (KAY, ADR-112); kurulum anahtarı kapalıyken açılamaz."""
    return RunDetailSettingsService(scope, installed=get_portal_settings().run_detail_enabled)


def get_task_triggers(scope: PgTenantScope = Depends(get_scope), limiter: RateLimiter = Depends(get_rate_limiter),
                      box: Crypto = Depends(get_api_secret_box)) -> TaskTriggers:
    """Görev olay tetikleyicisi (OT O2): sır API_SECRETS_KEY ile şifreli; adres API ana makinesinde."""
    return TaskTriggers(scope, box, limiter, get_portal_settings().public_api_url)


def build_task_fire(state: AppState) -> TaskFire:
    s = get_portal_settings()
    issuer = LiteLLMAdmin(state.http, **s.litellm_admin_kwargs(),
                          models=get_model_catalog())
    store = RedisChatKeyStore(state.redis, make_crypto("call-keys", None))     # Redis'te şifreli (SG F1.7)
    keys = CallKeysAdapter(issuer, store, RedisRateLimiter(state.redis))
    return TaskFire(tenant_scope(state), DbosTaskScheduler(state.jobs_client), keys.task_key,
                    HttpTaskRuns(state.agent_http))
