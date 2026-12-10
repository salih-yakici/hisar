"""guard-service bağlaması (KS adım 10): koruma belirteci doğrulayıcısının açık anahtarları kasadan
(`TransitSigner.public_jwks`, bütün sürümler), `GUARD_JOB_JWKS` yalnızca yerel / test yedeği; kurumun yargıç anahtarı
kurum takımından `CallKeys.judge_key` ile, takımsız kurumda yargıç yapılamaz (K3)."""
import hashlib
import json
from uuid import uuid4

import jwt
import pytest

from apps.guard_service import dependencies as deps
from apps.guard_service.config import GuardSettings
from hisar_core.crypto import VaultRequiredError
from modules.guard.ports import JudgeUnavailableError
from tests.modules.guard.gateway_support import _KEYS, MemoryJudgeKeys, guard_tokens


class Signer:
    def __init__(self, jwks):
        self.jwks = jwks

    def public_jwks(self):
        return self.jwks


def _public(name: str) -> dict:
    key = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(_KEYS[name].public_key()))
    return {"keys": [{**key, "kid": f"{name}-v1", "alg": "RS256", "use": "sig"}]}


async def test_verifier_reads_public_keys_from_the_vault(monkeypatch):
    signers = {"guard-agent": Signer(_public("guard-agent")), "guard-runs": Signer(_public("guard-runs"))}
    monkeypatch.setattr(deps, "make_signer", lambda name: signers[name])
    v = deps.token_verifier(GuardSettings(guard_job_jwks=None))
    tenant = uuid4()
    for name in ("guard-agent", "guard-runs"):
        token = await guard_tokens(name).for_tenant(tenant)
        assert v.verify_claims(token, name)[0] == tenant
    foreign = await guard_tokens("yabanci").for_tenant(tenant)
    assert v.verify_claims(foreign, "guard-agent") is None


def test_env_jwks_only_in_relaxed_env(monkeypatch):
    monkeypatch.setattr(deps, "make_signer", lambda name: None)
    local = json.dumps(_public("guard-agent"))
    monkeypatch.setattr(deps, "relaxed_env", lambda: True)
    deps.token_verifier(GuardSettings(guard_job_jwks=local))
    with pytest.raises(RuntimeError):
        deps.token_verifier(GuardSettings(guard_job_jwks=None))
    monkeypatch.setattr(deps, "relaxed_env", lambda: False)
    with pytest.raises(VaultRequiredError):
        deps.token_verifier(GuardSettings(guard_job_jwks=local))


class Tenants:
    def __init__(self, bindings):
        self.bindings = bindings

    async def binding(self, tenant_id):
        return self.bindings.get(tenant_id)


class Keys:
    def __init__(self):
        self.calls = []

    async def forget_judge_key(self, tenant_id, model):
        pass

    async def judge_key(self, tenant_id, team, model):
        self.calls.append((tenant_id, team, model))
        return "sk-judge"


async def test_judge_key_from_the_tenants_team(monkeypatch):
    acme, orphan = uuid4(), uuid4()
    keys = Keys()
    monkeypatch.setattr(deps, "CallKeysAdapter", lambda *a: keys)
    monkeypatch.setattr(deps, "PgTenantGuard", lambda sessions: Tenants({acme: ("active", "team-acme"),
                                                                        orphan: ("active", None)}))
    monkeypatch.setattr(deps, "make_crypto", lambda *a: None)
    marks = MemoryJudgeKeys()
    key_for, forget = deps.judge_keys(GuardSettings(litellm_admin_token="g" * 32), None, None, None, marks)
    assert forget == keys.forget_judge_key
    assert await key_for(acme, "hisar-qwen") == "sk-judge"
    assert keys.calls == [(acme, "team-acme", "hisar-qwen")]
    # KYR yargıç güvencesi: anahtarın LiteLLM `user_api_key_hash` biçimindeki özeti (SHA-256) kaydedilir, kendisi değil
    assert marks.hashes == {hashlib.sha256(b"sk-judge").hexdigest()}
    for tenant in (orphan, uuid4()):
        with pytest.raises(JudgeUnavailableError):
            await key_for(tenant, "hisar-qwen")


def test_service_token_callers_are_portal_and_ops_only():
    """KS adım 24c: agent-service / runs-worker guard-service iç ucunu çağırmaz (kural taşıma ucu kalktı); imzalı koruma
    belirteci geçitte doğrulanır (`token_verifier`)."""
    assert set(GuardSettings().service_tokens()) == {"portal-api", "ops-api"}

