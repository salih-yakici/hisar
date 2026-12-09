"""guard-service bileşimi (KS): port → adaptör. Somut sınıfları bilen tek yer (ANAYASA §4).

Kiracı işlemi yalnızca guard tabloları + kısıtlar (`GuardCheckUnit`): studio ve denetim kaydına yetki yok. Kurum
takımdan (platform `TenantGuard`), saat dilimi platform sözleşmesinden. Yargıç anahtarı kurumun takımından (K1):
`CallKeys.judge_key` adım 10'da bağlanır; o zamana kadar yargıç modeli seçilemez (ops ucu adım 10), anahtar istenmez.
Dış koruma API'sinde müşteri anahtarı LiteLLM'e kendisiyle sorulur (`LiteLLMApiKeys`; ana anahtar yok), hız sınırı
Redis'te `guard:rl:*`.
"""
from __future__ import annotations

import json
from collections.abc import AsyncGenerator, Awaitable, Callable, Mapping
from contextlib import asynccontextmanager
from dataclasses import dataclass
from uuid import UUID

import httpx
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from apps.guard_service.config import GuardSettings
from hisar_core.db import tenant_session
from hisar_core.job_token import JobTokenVerifier
from hisar_core.limits import Limit
from hisar_core.ratelimit import RedisRateLimiter
from modules.guard.adapters.llm_judge import LlmJudge, LlmJudgeModel, load_judge_prompt
from modules.guard.adapters.pack import load_pack
from modules.guard.adapters.pg_activity import PgActivityRepository
from modules.guard.adapters.pg_floors import PgFloorRepository
from modules.guard.adapters.pg_profiles import PgProfileRepository
from modules.guard.adapters.pg_settings import PgModelChanges
from modules.guard.adapters.redis_stream_state import RedisStreamStates
from modules.guard.contract import GUARD_TOKEN_AUDIENCE, GUARD_TOKEN_SIGNERS, Pack
from modules.guard.ports import GuardCheckScope, GuardCheckUnit, Judge, JudgeUnavailableError, ModelChange
from modules.guard.services.activity import ActivityService
from modules.guard.services.checks import ChecksService
from modules.guard.services.gateway import GatewayService, TeamTenants
from modules.guard.services.public_api import GuardApi
from modules.guard.services.rules import PolicyLoader, RulesService
from modules.inference.adapters.litellm_chat import LiteLLMChat
from modules.inference.adapters.toml_catalog import catalog
from modules.inference.contract import ModelKind, ModelState
from modules.platform.adapters.litellm_keys import LiteLLMApiKeys
from modules.platform.adapters.pg_limits import PgTenantLimits
from modules.platform.adapters.pg_tenant_guard import PgTenantGuard
from modules.platform.adapters.pg_tenant_timezones import PgTenantTimezones
from modules.platform.contract import ApiKeys

KeyFor = Callable[[UUID, str], Awaitable[str]]


@dataclass(frozen=True)
class _Unit:
    guard_profiles: PgProfileRepository
    guard_floor: PgFloorRepository
    guard_activity: PgActivityRepository
    limits: Callable[[], Awaitable[Mapping[Limit, int]]]

    async def effective_limits(self) -> Mapping[Limit, int]:
        return await self.limits()


def check_scope(sessions: async_sessionmaker[AsyncSession], limits: PgTenantLimits) -> GuardCheckScope:
    @asynccontextmanager
    async def scope(tenant_id: UUID) -> AsyncGenerator[GuardCheckUnit]:
        async with tenant_session(sessions, tenant_id) as s:
            yield _Unit(PgProfileRepository(s, tenant_id), PgFloorRepository(s, tenant_id),
                        PgActivityRepository(s, tenant_id), lambda: limits.effective(tenant_id))
    return scope


def token_verifier(settings: GuardSettings) -> JobTokenVerifier:
    """Koruma belirteci: yalnızca harness'ın iki kasa anahtarı (`guard-agent`, `guard-runs`), hedef guard-service."""
    jwks = json.loads(settings.guard_job_jwks or "{}")
    if not jwks.get("keys"):
        raise RuntimeError("GUARD_JOB_JWKS tanımlı değil (kasadaki koruma belirteci anahtarları)")
    return JobTokenVerifier(jwks, GUARD_TOKEN_AUDIENCE, frozenset(GUARD_TOKEN_SIGNERS.values()))


async def judge_key_unavailable(tenant_id: UUID, model: str) -> str:
    """Kurumun yargıç anahtarı adım 10'da (`CallKeys.judge_key`); öncesinde yargıç modeli seçilemediği için çağrılmaz.
    Çağrılırsa denetim yapılamaz sayılır (K3: istek geçer, `unchecked`)."""
    raise JudgeUnavailableError("denied")


def judge(settings: GuardSettings, sessions: async_sessionmaker[AsyncSession], http: httpx.AsyncClient,
          timeout_ms: int, key_for: KeyFor = judge_key_unavailable) -> Judge:
    cat = catalog(settings.models_file, settings.model_backend)

    def name_of(key: str) -> str | None:        # açık müşteri sohbet modeli (ops seçimi bunu yazar, adım 10)
        m = cat.models.get(key)
        return m.name if m and m.kind == ModelKind.CHAT and m.customer and m.state == ModelState.ACTIVE else None

    async def latest() -> ModelChange | None:
        async with sessions() as s:
            return await PgModelChanges(s).latest()

    prompt = load_judge_prompt(settings.catalog_dir / "guardrails" / "judge.yaml")
    return LlmJudge(LiteLLMChat(http, timeout_ms / 1000), key_for, LlmJudgeModel(latest, name_of), prompt, timeout_ms)


@dataclass(frozen=True)
class GuardServices:
    gateway: GatewayService
    checks: ChecksService
    rules: RulesService
    verifier: JobTokenVerifier
    api: GuardApi
    api_keys: ApiKeys


def build(settings: GuardSettings, sessions: async_sessionmaker[AsyncSession], redis: Redis,
          http: httpx.AsyncClient, defaults: Mapping[Limit, int], *, judge_impl: Judge | None = None,
          verifier: JobTokenVerifier | None = None, pack: Pack | None = None) -> GuardServices:
    """`judge_impl`, `verifier`, `pack` yalnızca testlerde (sahte yargıç, test anahtarı)."""
    pack = pack or load_pack(settings.catalog_dir / "guardrails" / "kvkk.yaml")
    scope = check_scope(sessions, PgTenantLimits(sessions, defaults))
    activity = ActivityService(scope, PgTenantTimezones(sessions))
    the_judge = judge_impl or judge(settings, sessions, http, defaults[Limit.GUARD_JUDGE_TIMEOUT_MS])
    loader = PolicyLoader(scope, pack)
    verifier = verifier or token_verifier(settings)
    tenants = PgTenantGuard(sessions)
    gateway = GatewayService(TeamTenants(tenants), verifier.verify_claims, loader, pack, the_judge, activity,
                             RedisStreamStates(redis))
    checks = ChecksService(scope, pack, the_judge, activity)
    return GuardServices(gateway, checks, RulesService(loader, pack), verifier,
                         GuardApi(scope, checks, RedisRateLimiter(redis, "guard:")), LiteLLMApiKeys(http, tenants))
