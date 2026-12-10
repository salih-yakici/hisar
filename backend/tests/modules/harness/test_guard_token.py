"""Koruma belirteci (KS adım 13, ADR-104 Ek 5): asistan çalıştırmasının model çağrısı imzalı `hisar-guard-token` taşır
(kurum, profil, anlamsal; `aud = guard-service`); profil ve anlamsal anahtar asistanın kendi tanımından (taslak ve alt
asistan dahil), değerlendirme kanalı aynı yoldan. Asistansız düz model çağrısında belirteç yok. İmza sahte
anahtarla (`JobTokens`), doğrulama guard-service'in kullandığı `JobTokenVerifier`'la."""
import json
import uuid
from dataclasses import replace

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from hisar_core.crypto import CryptoError
from hisar_core.headers import GUARD_TOKEN_HEADER
from hisar_core.job_token import JobTokens, JobTokenVerifier
from modules.guard.contract import GUARD_TOKEN_AUDIENCE, GUARD_TOKEN_SIGNERS, GuardInputMode
from modules.harness.adapters.litellm import LiteLLMGateway
from modules.harness.domain import assistant as assistants
from modules.harness.domain.caller import CallerKey, GuardSelection
from modules.harness.ports import StoredAssistant
from modules.harness.services.chat_service import ChatService
from modules.studio.contract import Definition, Delegate, RetrievalMode
from tests.modules.harness.test_agent_runner import (
    CALLER,
    COL,
    Limits,
    ScriptedModel,
    Store,
    answer,
    body,
    runner,
    tool_call,
)

SIGNER = GUARD_TOKEN_SIGNERS["agent-service"]
PORTAL = CallerKey(key="sk-chat", tenant_id=CALLER.tenant_id, alias="acme/portal", team_id="t", purpose="portal-chat",
                   user="u-ayse")
_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
PROFILE = str(uuid.uuid4())


async def _sign(claims: dict) -> str:
    return jwt.encode(claims, _KEY, algorithm="RS256", headers={"kid": f"{SIGNER}-v1"})


def _verifier() -> JobTokenVerifier:
    jwk = {**json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(_KEY.public_key())), "kid": f"{SIGNER}-v1",
           "alg": "RS256", "use": "sig"}
    return JobTokenVerifier({"keys": [jwk]}, GUARD_TOKEN_AUDIENCE, frozenset(GUARD_TOKEN_SIGNERS.values()))


class _Sse(httpx.AsyncByteStream):
    async def __aiter__(self):
        yield b'data: {"choices": [{"index": 0, "delta": {"content": "ok"}}]}\n\n'
        yield b"data: [DONE]\n\n"


def _gateway(seen: list[httpx.Request], sign=_sign, stream: bool = False) -> LiteLLMGateway:
    def answer_(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if stream:
            return httpx.Response(200, headers={"content-type": "text/event-stream"}, stream=_Sse())
        return httpx.Response(200, json={"choices": [{"message": {"role": "assistant", "content": "ok"}}]})
    client = httpx.AsyncClient(transport=httpx.MockTransport(answer_), base_url="http://litellm")
    return LiteLLMGateway(client, JobTokens(sign, SIGNER, GUARD_TOKEN_AUDIENCE).for_tenant)


async def test_assistant_call_carries_a_verifiable_guard_token():
    seen: list[httpx.Request] = []
    caller = replace(CALLER, guard=GuardSelection(PROFILE, semantic=False))
    await _gateway(seen).complete(caller, {"model": "m", "messages": []})
    verified = _verifier().verify_claims(seen[0].headers[GUARD_TOKEN_HEADER], SIGNER)
    assert verified == (CALLER.tenant_id, {"profile": PROFILE, "semantic": False, "input": "skip"})
    seen.clear()                                    # KSD K2: girdi kipi imzalı iddia (judge yalnızca seçimden)
    await _gateway(seen).complete(replace(caller, guard=replace(caller.guard, input=GuardInputMode.JUDGE)),
                                  {"model": "m", "messages": []})
    claims = _verifier().verify_claims(seen[0].headers[GUARD_TOKEN_HEADER], SIGNER)[1]
    assert claims["input"] == "judge" and "hisar_guard_input" not in seen[0].content.decode()


async def test_profileless_assistant_still_sends_the_semantic_claim():
    seen: list[httpx.Request] = []
    await _gateway(seen, stream=True).open_stream(replace(CALLER, guard=GuardSelection()), {"model": "m"})
    assert _verifier().verify_claims(seen[0].headers[GUARD_TOKEN_HEADER], SIGNER) == (
        CALLER.tenant_id, {"semantic": True, "input": "skip"})


class _Limits:
    async def get(self, tenant_id, limit):
        return 100_000


@pytest.mark.parametrize("stream", [False, True])
async def test_plain_model_call_has_no_guard_token(stream):
    """Düz model (`ChatService._passthrough`): çağıranın koruma seçimi yok → belirteç gitmez (geçit kurum
    varsayılanı)."""
    seen: list[httpx.Request] = []
    out = await ChatService(_gateway(seen, stream=stream), _Limits()).run(
        CALLER, {"model": "m", "stream": stream, "messages": [{"role": "user", "content": "selam"}]})
    if stream:
        [_ async for _ in out.chunks]
    assert GUARD_TOKEN_HEADER not in seen[0].headers and seen[0].headers["authorization"] == "Bearer sk-acme"


async def test_unsigned_token_does_not_stop_the_call(caplog):
    """Kasa imzalayamazsa (K3) çağrı belirteçsiz sürer, metinsiz uyarı."""
    async def broken(claims: dict) -> str:
        raise CryptoError("imzalanamadı (guard-agent: ConnectionError)")
    seen: list[httpx.Request] = []
    await _gateway(seen, sign=broken).complete(replace(CALLER, guard=GuardSelection()), {"model": "m"})
    assert GUARD_TOKEN_HEADER not in seen[0].headers
    assert [r.message for r in caplog.records if r.name == "hisar.agent"] == ["guard.token_unsigned"]


class _Recording(ScriptedModel):
    """Her model çağrısının koruma seçimini kaydeder."""

    def __init__(self, *messages):
        super().__init__(*messages)
        self.guards: list[GuardSelection | None] = []

    async def complete(self, caller, body):
        self.guards.append(caller.guard)
        return await super().complete(caller, body)

    async def stream_chat(self, caller, body):
        self.guards.append(caller.guard)
        return await super().stream_chat(caller, body)


JUDGE = GuardInputMode.JUDGE


def _definition(**kw) -> Definition:
    return Definition("medium", "Asistan.", (), 0.1, **kw)


async def test_runner_calls_carry_the_assistant_definition_and_eval_channel_is_the_same():
    model = _Recording(answer("ok"), answer("ok"))
    store_items = StoredAssistant("ik", "İK", _definition(guard_profile=PROFILE, semantic_guard=False), ())
    r = runner(model, store=Store(store_items))
    await r.handle(CALLER, body(model="assistant:ik"))
    await r.handle(replace(CALLER, purpose="portal-chat"),
                   body(model="assistant:ik", metadata={"hisar_channel": "eval"}))
    assert model.guards == [GuardSelection(PROFILE, False, JUDGE)] * 2      # her koşunun ilk turu girdiyi yargılatır


async def test_builtin_assistant_without_profile_and_router_call_carry_a_selection(monkeypatch):
    """Profilsiz asistan: belirteç yine gider (kurum varsayılanı, anlamsal açık); arama kipi ön kararı da aynı
    seçimle (asistanın kendi çağrısı), girdi kipi `skip` (KSD K2: yalnızca ana çağrının ilk turu `judge`)."""
    monkeypatch.setitem(assistants.BUILTIN_ASSISTANTS, "document-assistant",
                        replace(assistants.DOCUMENT_ASSISTANT, retrieval=RetrievalMode.ROUTED, require_sources=False))
    model = _Recording(answer("HAYIR"), answer("Merhaba"))
    await runner(model).handle(CALLER, body(messages=[{"role": "user", "content": "merhaba"}]))
    assert model.guards == [GuardSelection(), GuardSelection(input=JUDGE)]


async def test_sub_assistant_uses_its_own_selection():
    boss = StoredAssistant("yonetici", "Yönetici", _definition(delegates=(Delegate("hukuk", "Hukuk sorusu"),)),
                           (COL,))
    legal = StoredAssistant("hukuk", "Hukuk", _definition(guard_profile=PROFILE), ())
    model = _Recording(tool_call("ask_assistant", {"assistant": "hukuk", "question": "İzin?"}), answer("On dört."),
                       answer("On dört gün."))
    await runner(model, limits=Limits(delegates_per_assistant=3), store=Store(boss, legal)).handle(
        CALLER, body(model="assistant:yonetici"))
    # kökün ilk turu ve alt asistanın ilk turu judge (kendi ara katmanı); kökün araç sonrası turu skip
    assert model.guards == [GuardSelection(input=JUDGE), GuardSelection(PROFILE, input=JUDGE), GuardSelection()]


def test_selection_comes_from_the_definition_for_drafts_too():
    """Taslak da `from_definition` ile kurulur: seçim tanımdan, eski tanımda (alansız) varsayılan."""
    d = _definition(guard_profile=PROFILE, semantic_guard=False)
    assert assistants.AssistantDefinition.from_definition("taslak", "Taslak", d).guard == GuardSelection(PROFILE,
                                                                                                         False)
    old = Definition.from_dict({"model": "medium", "system_prompt": "x", "tools": [], "temperature": 0.1})
    assert assistants.AssistantDefinition.from_definition("eski", "Eski", old).guard == GuardSelection()
    assert GuardSelection(PROFILE, False).claims() == {"profile": PROFILE, "semantic": False, "input": "skip"}
    assert GuardSelection(input=JUDGE).claims() == {"semantic": True, "input": "judge"}
    assert CallerKey("k", uuid.uuid4(), None).guard is None


async def test_tool_round_and_approval_resume_are_skip_first_round_is_judge():
    """KSD K2: yeni girdinin ilk turu `judge`, aynı koşunun araç sonrası turu `skip`; onaydan devam yeni girdi değil
    (`abefore_agent`'tan geçmez, istekte araç turu var) → bütün çağrıları `skip`."""
    from tests.modules.harness.test_mcp_write import ARGS, Client, Pending, ask
    from tests.modules.harness.test_mcp_write import runner as write_runner

    pending, client = Pending(), Client()
    first = _Recording(tool_call("jira__createJiraIssue", ARGS))
    out = await write_runner(first, client=client, pending=pending).handle(PORTAL, ask())
    assert first.guards == [GuardSelection(input=JUDGE)]
    action_id = out.body["metadata"]["pending_action"]["id"]
    resumed = _Recording(tool_call("jira__searchJiraIssuesUsingJql", {"jql": "key = SCRUM-12"}, cid="c3"),
                         answer("Tamam."))
    await write_runner(resumed, client=client, pending=pending).handle(
        PORTAL, ask("Onaylıyorum", hisar_action={"id": action_id, "decision": "approve"}))
    assert resumed.guards == [GuardSelection()] * 2


async def test_summary_call_is_skip_and_the_answer_call_is_judge():
    """Bağlam özeti çağrısı (çerçevenin özet ara katmanı, ara katman zincirinin dışında) `skip`: özet isteminin
    talimat metni girdi gibi yargılanmaz; asıl cevap çağrısı `judge`."""
    from tests.modules.harness.test_agent_runner import Limits as RunnerLimits

    history = [{"role": r, "content": f"eski {i} " + "x" * 400} for i in range(6) for r in ("user", "assistant")] + [
        {"role": "user", "content": "Yıllık izin kaç gün?"}]
    model = _Recording(answer("## AMAÇ\nİzin. ## ÖZET\nEski konuşma."), answer("On dört gün."))
    limits = RunnerLimits(context_summary_trigger_pct=10, context_summary_keep_pct=10)
    await runner(model, limits=limits).handle(CALLER, body(messages=history))
    summary_body = model.calls[0][1]["messages"]
    assert "Özetlenecek iletiler" in summary_body[-1]["content"]
    assert model.guards == [GuardSelection(), GuardSelection(input=JUDGE)]
