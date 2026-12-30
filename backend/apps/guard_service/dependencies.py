"""guard-service bileşimi (KS): port → adaptör. Somut sınıfları bilen tek yer (ANAYASA §4).

Kiracı işlemi yalnızca guard tabloları + kısıtlar (`GuardCheckUnit`): studio ve denetim kaydına yetki yok. Kurum
takımdan (platform `TenantGuard`), saat dilimi platform sözleşmesinden. Yargıç anahtarı kurumun takımından (K1):
`CallKeys.judge_key` (litellm-admin geçidi üzerinden, guard-service'in kendi belirteciyle).
Aldığı her yargıç anahtarının SHA-256 özeti `guard:judgekey:*`'de (KYR yargıç güvencesi: yönlendirme aşaması o anahtarla
gelen isteği işlemez); yönlendirme kararı `guard:redirect:*`.
Dış koruma API'sinde müşteri anahtarı LiteLLM'e kendisiyle sorulur (`LiteLLMApiKeys`; ana anahtar yok), hız sınırı
Redis'te `guard:rl:*`.
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import AsyncGenerator, Awaitable, Callable, Mapping
from contextlib import asynccontextmanager
from dataclasses import dataclass
from uuid import UUID

import httpx
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from apps.guard_service.config import GuardSettings
from hisar_core.config import relaxed_env
from hisar_core.crypto import VaultRequiredError, make_crypto, make_signer
from hisar_core.db import tenant_session
from hisar_core.job_token import JobTokenVerifier
from hisar_core.json_values import as_array
from hisar_core.limits import Limit
from hisar_core.ratelimit import RedisRateLimiter
from modules.guard.adapters.llm_judge import LlmJudge, LlmJudgeModel, load_judge_prompt
from modules.guard.adapters.pack import load_pack
from modules.guard.adapters.pg_activity import PgActivityRepository
from modules.guard.adapters.pg_floors import PgFloorRepository
from modules.guard.adapters.pg_profiles import PgProfileRepository
from modules.guard.adapters.pg_settings import PgModelChanges
from modules.guard.adapters.redis_judge_health import RedisJudgeHealth
from modules.guard.adapters.redis_redirect_memory import RedisJudgeKeyMarks, RedisRedirectMemory
from modules.guard.adapters.redis_stream_state import RedisStreamStates
from modules.guard.adapters.storage_masker import StorageMasker
from modules.guard.contract import GUARD_TOKEN_AUDIENCE, GUARD_TOKEN_SIGNERS, Pack, TenantMasking
from modules.guard.ports import (
    GuardCheckScope,
    GuardCheckUnit,
    Judge,
    JudgeHealth,
    JudgeKeyMarks,
    JudgeUnavailableError,
    ModelChange,
)
from modules.guard.services.activity import ActivityService
from modules.guard.services.checks import ChecksService
from modules.guard.services.excerpts import ExcerptService
from modules.guard.services.gateway import GatewayService, TeamTenants
from modules.guard.services.image_gate import ImageGate
from modules.guard.services.public_api import GuardApi
from modules.guard.services.redirect_stage import RedirectStage
from modules.guard.services.rules import PolicyLoader
from modules.guard.services.status import ServiceStatusReporter
from modules.inference.adapters.litellm_chat import LiteLLMChat
from modules.inference.adapters.toml_catalog import catalog
from modules.platform.adapters.call_keys import CallKeysAdapter
from modules.platform.adapters.litellm_admin import LiteLLMAdmin
from modules.platform.adapters.litellm_keys import LiteLLMApiKeys
from modules.platform.adapters.pg_limits import PgTenantLimits
from modules.platform.adapters.pg_tenant_guard import PgTenantGuard
from modules.platform.adapters.pg_tenant_timezones import PgTenantTimezones
from modules.platform.adapters.redis_call_keys import RedisChatKeyStore
from modules.platform.contract import ApiKeys

KeyFor = Callable[[UUID, str], Awaitable[str]]
ForgetKey = Callable[[UUID, str], Awaitable[None]]
REDIS_PREFIX = "guard:"         # Redis ACL yalnızca guard:* (hız sınırı, akış durumu, yargıç anahtarı, yönlendirme)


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
    """Koruma belirteci: yalnızca harness'ın iki kasa anahtarı (`guard-agent`, `guard-runs`), hedef guard-service.
    Açık anahtarlar kasa kuruluysa kasadan (`TransitSigner.public_jwks`, bütün sürümler; ops-api `portal-client`
    emsali); `GUARD_JOB_JWKS` yalnızca yerel / test yedeği."""
    signers = [make_signer(name) for name in GUARD_TOKEN_SIGNERS.values()]
    if all(signers):
        jwks: dict[str, object] = {"keys": [k for signer in signers if signer
                                            for k in as_array(signer.public_jwks().get("keys"))]}
    elif relaxed_env():
        jwks = json.loads(settings.guard_job_jwks or "{}")
    else:
        raise VaultRequiredError("koruma belirteci anahtarları kasa ister (guard-agent, guard-runs)")
    if not as_array(jwks.get("keys")):
        raise RuntimeError("koruma belirteci anahtarları yok (kasa ya da yerelde GUARD_JOB_JWKS)")
    return JobTokenVerifier(jwks, GUARD_TOKEN_AUDIENCE, frozenset(GUARD_TOKEN_SIGNERS.values()))


def judge_keys(settings: GuardSettings, sessions: async_sessionmaker[AsyncSession], redis: Redis,
               http: httpx.AsyncClient, marks: JudgeKeyMarks) -> tuple[KeyFor, ForgetKey]:
    """Kurumun yargıç anahtarı (K1): kurum takımında, `CallKeys.judge_key` (litellm-admin geçidi, guard-service'in
    kendi belirteciyle — 9a kuralı); önbellek Redis `guard:chatkey:*`, ham anahtar kasada şifreli (`call-keys`).
    Her anahtarın SHA-256 özeti (LiteLLM `user_api_key_hash`) `marks`'a yazılır (KYR yargıç güvencesi)."""
    issuer = LiteLLMAdmin(http, base_url=settings.litellm_admin_url, master_key=settings.litellm_admin_token or "")
    keys = CallKeysAdapter(issuer, RedisChatKeyStore(redis, make_crypto("call-keys", None), prefix=REDIS_PREFIX),
                           RedisRateLimiter(redis, REDIS_PREFIX))
    tenants = PgTenantGuard(sessions)

    async def key_for(tenant_id: UUID, model: str) -> str:
        binding = await tenants.binding(tenant_id)
        if binding is None or not binding[1]:
            raise JudgeUnavailableError("denied")        # takımsız kurum: harcama yazılacak hesap yok
        key = await keys.judge_key(tenant_id, binding[1], model)
        await marks.mark(hashlib.sha256(key.encode()).hexdigest())
        return key
    return key_for, keys.forget_judge_key


def judge_model(settings: GuardSettings, sessions: async_sessionmaker[AsyncSession]) -> LlmJudgeModel:
    """Seçili yargıç modelinin dış adı (`guard_model_changes` son satırı, katalogda açık müşteri sohbet modeli)."""
    cat = catalog(settings.models_file, settings.model_backend)

    async def latest() -> ModelChange | None:
        async with sessions() as s:
            return await PgModelChanges(s).latest()
    return LlmJudgeModel(latest, cat.name_of)


def judge(settings: GuardSettings, http: httpx.AsyncClient, timeout_ms: int, model: LlmJudgeModel,
          keys: tuple[KeyFor, ForgetKey], health: JudgeHealth) -> Judge:
    key_for, forget = keys
    prompt = load_judge_prompt(settings.catalog_dir / "guardrails" / "judge.yaml")
    return LlmJudge(LiteLLMChat(http, timeout_ms / 1000), key_for, model, prompt, timeout_ms, forget_key=forget,
                    failed=health.failed)


@dataclass(frozen=True)
class GuardServices:
    gateway: GatewayService
    checks: ChecksService
    verifier: JobTokenVerifier
    api: GuardApi
    api_keys: ApiKeys
    status: ServiceStatusReporter
    masking: TenantMasking        # web araması sorgusu (WA, `/internal/mask`): saklama maskesiyle aynı kural
    excerpts: ExcerptService      # koşu ayrıntısı (KAY, `/internal/mask-batch`)


def build(settings: GuardSettings, sessions: async_sessionmaker[AsyncSession], redis: Redis,
          http: httpx.AsyncClient, defaults: Mapping[Limit, int], *, judge_impl: Judge | None = None,
          verifier: JobTokenVerifier | None = None, pack: Pack | None = None) -> GuardServices:
    """`judge_impl`, `verifier`, `pack` yalnızca testlerde (sahte yargıç, test anahtarı)."""
    pack = pack or load_pack(settings.catalog_dir / "guardrails" / "kvkk.yaml")
    scope = check_scope(sessions, PgTenantLimits(sessions, defaults))
    activity = ActivityService(scope, PgTenantTimezones(sessions))
    model, health, marks = judge_model(settings, sessions), RedisJudgeHealth(redis), RedisJudgeKeyMarks(redis)
    the_judge = judge_impl or judge(settings, http, defaults[Limit.GUARD_JUDGE_TIMEOUT_MS], model,
                                    judge_keys(settings, sessions, redis, http, marks), health)
    loader = PolicyLoader(scope, pack)
    verifier = verifier or token_verifier(settings)
    tenants = PgTenantGuard(sessions)
    gateway = GatewayService(TeamTenants(tenants), verifier.verify_claims, loader, pack, the_judge, activity,
                             RedisStreamStates(redis), RedirectStage(RedisRedirectMemory(redis), marks),
                             ImageGate(scope))
    checks = ChecksService(scope, pack, the_judge, activity)
    masking = StorageMasker(sessions, pack)
    return GuardServices(gateway, checks, verifier,
                         GuardApi(scope, checks, RedisRateLimiter(redis, REDIS_PREFIX)), LiteLLMApiKeys(http, tenants),
                         ServiceStatusReporter(model.current, health), masking, ExcerptService(masking))
