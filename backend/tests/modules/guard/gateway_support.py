"""guard-service API testlerinin ortak kurgusu (KS adım 7): sahte kapsam (`tests/contracts/guard/fakes.py`), sahte
takım → kurum, bellek içi akış durumu, yönlendirme belleği ve yargıç anahtarı kaydı (KYR), test anahtarlarıyla imzalı koruma belirteci ve LiteLLM 1.103.4 istek biçimi
(`GenericGuardrailAPIRequest`; canlı deneme `scratchpad/ks7b-exp`)."""
from __future__ import annotations

import json
import secrets
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

import httpx
import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import FastAPI

from apps.guard_service.api import gateway, internal, public
from apps.guard_service.dependencies import GuardServices
from hisar_core import errors
from hisar_core.headers import GUARD_TOKEN_HEADER, LEGACY_GUARD_TOKEN_HEADER
from hisar_core.identity import Actor, Principal, Role
from hisar_core.job_token import JobTokens, JobTokenVerifier
from modules.guard.contract import (
    GUARD_TOKEN_AUDIENCE,
    Category,
    CustomRule,
    EntityRule,
    JudgeError,
    Mode,
    Policy,
    RuleAction,
    Rules,
)
from modules.guard.ports import StreamState
from modules.guard.services.activity import ActivityService
from modules.guard.services.checks import ChecksService
from modules.guard.services.excerpts import ExcerptService
from modules.guard.services.gateway import GatewayService, TeamTenants
from modules.guard.services.image_gate import ImageGate
from modules.guard.services.profiles import ProfilesService
from modules.guard.services.public_api import GuardApi
from modules.guard.services.redirect_stage import RedirectStage
from modules.guard.services.rules import PolicyLoader
from modules.guard.services.status import ServiceStatusReporter
from tests.contracts.conftest import DEFAULTS
from tests.contracts.guard.fakes import FakeJudge, FakeTenantMasking, GuardStore, fake_scope
from tests.contracts.platform.fakes.api_keys import FakeApiKeys
from tests.contracts.platform.fakes.tenant_guard import FakeTenantGuard
from tests.modules.guard.support import PACK

TCKN = "10000000146"
SECRET = "g" * 32
# guard-service çağıranları (GuardSettings); agent-service / runs-worker yalnızca `/internal/mask` (WA), iki ayrı değer
TOKENS = {"portal-api": ("p" * 32, None), "ops-api": ("o" * 32, None),
          "agent-service": (secrets.token_urlsafe(32), None), "runs-worker": (secrets.token_urlsafe(32), None)}
RETIRED_CALLER_TOKEN = "a" * 32       # eşlemede olmayan belirteç (KS adım 24c'de kalkan eski agent-service belirteci)
_KEYS = {n: rsa.generate_private_key(public_exponent=65537, key_size=2048) for n in ("guard-agent", "guard-runs",
                                                                                    "yabanci")}
RULES = Rules(input={Category.THREAT: RuleAction.BLOCK}, entities={"tckn": EntityRule(True, "MASK")},
              custom=(CustomRule("keyword", "Gizli", "kartal", "BLOCK"),), scan_output=True)


def _sign(name: str):
    async def sign(claims: dict[str, Any]) -> str:
        return jwt.encode(claims, _KEYS[name], algorithm="RS256", headers={"kid": f"{name}-v1"})
    return sign


def guard_tokens(name: str = "guard-agent", audience: str = GUARD_TOKEN_AUDIENCE, ttl_s: int = 300) -> JobTokens:
    return JobTokens(_sign(name), name, audience, ttl_s=ttl_s)


def verifier() -> JobTokenVerifier:
    keys = [{**json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(_KEYS[n].public_key())), "kid": f"{n}-v1",
             "alg": "RS256", "use": "sig"} for n in ("guard-agent", "guard-runs")]
    return JobTokenVerifier({"keys": keys}, GUARD_TOKEN_AUDIENCE, frozenset({"guard-agent", "guard-runs"}))


async def expired_token(tenant: UUID) -> str:
    now = int(time.time()) - 1000
    return await _sign("guard-agent")({"iss": "guard-agent", "aud": GUARD_TOKEN_AUDIENCE, "tid": str(tenant),
                                       "iat": now, "exp": now + 300})


class MemoryStreams:
    def __init__(self) -> None:
        self.states: dict[str, StreamState] = {}
        self.seen: dict[str, set[tuple[str, str, str]]] = {}

    async def get(self, call_id: str) -> StreamState | None:
        return self.states.get(call_id)

    async def put(self, call_id: str, state: StreamState) -> None:
        self.states[call_id] = state

    async def first_seen(self, call_id, keys):
        seen = self.seen.setdefault(call_id, set())
        fresh = frozenset(k for k in keys if k not in seen)
        seen.update(fresh)
        return fresh


class MemoryRedirects:
    """`RedisRedirectMemory` sahtesi (anahtar → konu kimlikleri; ömür testte dolmaz)."""

    def __init__(self) -> None:
        self.keys: dict[str, tuple[str, ...]] = {}

    async def recall(self, key: str) -> tuple[str, ...]:
        return self.keys.get(key, ())

    async def remember(self, key: str, topic_ids) -> None:
        self.keys[key] = tuple(topic_ids)

    async def forget(self, key: str) -> None:
        self.keys.pop(key, None)


class MemoryJudgeKeys:
    """`RedisJudgeKeyMarks` sahtesi."""

    def __init__(self) -> None:
        self.hashes: set[str] = set()

    async def mark(self, key_hash: str) -> None:
        self.hashes.add(key_hash)

    async def marked(self, key_hash: str) -> bool:
        return key_hash in self.hashes


class MemoryLimiter:
    """`RedisRateLimiter` sahtesi (sabit pencere; pencere testte ilerlemez)."""

    def __init__(self) -> None:
        self.counts: dict[str, int] = {}

    async def hit(self, bucket: str, limit: int, window_s: int, cost: int = 1) -> bool:
        self.counts[bucket] = self.counts.get(bucket, 0) + cost
        self.calls = getattr(self, "calls", 0) + 1
        return self.counts[bucket] <= limit


class Timezones:
    async def timezone(self, tenant_id: UUID) -> str:
        return "Europe/Istanbul"


@dataclass
class World:
    app: FastAPI
    store: GuardStore
    judge: Any
    acme: UUID
    globex: UUID
    services: GuardServices
    keys: FakeApiKeys
    redirects: MemoryRedirects
    judge_keys: MemoryJudgeKeys

    def actor(self, tenant: UUID | None = None) -> Principal:
        return Principal(tenant or self.acme, Actor.USER, "kc-owner", Role.OWNER)

    async def profile(self, mode: Mode, name: str = "Denetim", *, default: bool = False, tenant: UUID | None = None,
                      rules: Rules = RULES) -> UUID:
        svc = ProfilesService(fake_scope(self.store, DEFAULTS), PACK)
        created = await svc.create(self.actor(tenant), name, Policy(rules, mode), None)
        if default:
            await svc.set_default(self.actor(tenant), created.id, None)
        return created.id

    def client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app), base_url="http://guard")

    def counted(self) -> list[tuple[str, str, str, str]]:
        return sorted((k.side, k.rule_kind, k.rule, k.outcome) for (_, k), n in self.store.activity.items()
                      for _ in range(n))


class MemoryHealth:
    """`JudgeHealth` sahtesi (Redis `guard:judge:last_error` yerine)."""

    def __init__(self) -> None:
        self.error: JudgeError | None = None

    async def failed(self, reason: str) -> None:
        self.error = JudgeError(datetime.now(UTC), reason)

    async def last(self) -> JudgeError | None:
        return self.error


def world(judge: Any = None, limits: Any = DEFAULTS, model: str | None = "hisar-qwen") -> World:
    store, acme, globex = GuardStore(), uuid4(), uuid4()
    judge = judge or FakeJudge()
    scope = fake_scope(store, limits)
    activity = ActivityService(scope, Timezones())
    loader = PolicyLoader(scope, PACK)
    v = verifier()
    guard = FakeTenantGuard({acme: ("active", "team-acme"), globex: ("active", "team-globex")})
    keys = FakeApiKeys(guard)
    keys.add("sk-acme", "team-acme", {"tenant_id": str(acme)}, alias="acme-app")
    keys.add("sk-globex", "team-globex", {"tenant_id": str(globex)}, alias="globex-app")
    checks = ChecksService(scope, PACK, judge, activity)
    health = MemoryHealth()

    async def model_name() -> str | None:
        return model
    redirects, judge_keys = MemoryRedirects(), MemoryJudgeKeys()
    services = GuardServices(GatewayService(TeamTenants(guard), v.verify_claims, loader, PACK, judge, activity,
                                            MemoryStreams(), RedirectStage(redirects, judge_keys), ImageGate(scope)),
                             checks, v, GuardApi(scope, checks, MemoryLimiter()), keys,
                             ServiceStatusReporter(model_name, health), FakeTenantMasking(store, PACK),
                             ExcerptService(FakeTenantMasking(store, PACK)))
    app = FastAPI()
    errors.install(app, "guard-service", None)
    app.include_router(internal.router)
    app.include_router(gateway.router)
    app.include_router(public.router)
    app.state.services, app.state.service_tokens, app.state.gateway_secrets = services, TOKENS, (SECRET, None)
    return World(app, store, judge, acme, globex, services, keys, redirects, judge_keys)


def litellm_body(input_type: str, texts: list[str], *, team: str | None = "team-acme", token: str | None = None,
                 legacy_token: str | None = None, rows: list[dict[str, Any]] | None = None,
                 tool_calls: list[dict[str, Any]] | None = None, call_id: str = "call-1", stage: str | None = None,
                 key_hash: str = "hash-acme-key", images: list[Any] | None = None) -> dict[str, Any]:
    """LiteLLM 1.103.4 `GenericGuardrailAPIRequest.model_dump(mode="json")` biçimi. `token` yeni adla, `legacy_token`
    geçiş adıyla (ADR-104 Ek 5)."""
    headers = {"content-type": "application/json", "authorization": "[present]"}
    if token is not None:
        headers[GUARD_TOKEN_HEADER] = token
    if legacy_token is not None:
        headers[LEGACY_GUARD_TOKEN_HEADER] = legacy_token
    return {"input_type": input_type, "litellm_call_id": call_id, "litellm_trace_id": "trace-1",
            "structured_messages": rows, "images": images, "tools": None, "texts": texts,
            "request_data": {"user_api_key_team_id": team, "user_api_key_hash": key_hash,
                             "user_api_key_user_id": "default_user_id"},
            "request_headers": headers, "litellm_version": "1.103.4",
            "additional_provider_specific_params": {"stage": stage} if stage else {},
            "tool_calls": tool_calls, "model": "fake"}


def tool_call(arguments: str, call_id: str = "call_0") -> dict[str, Any]:
    return {"id": call_id, "type": "function", "function": {"name": "kayit", "arguments": arguments}}
