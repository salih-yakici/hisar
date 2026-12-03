"""Arama kipi ön kararı (RM adım 4, `services/retrieval_router.py`): tek kelime EVET / HAYIR, belirsizlik / zaman
aşımı / geçit hatası aramaya düşer, yalnızca son N kullanıcı / asistan iletisi gider, içerik loglanmaz. Sahte model
geçidiyle (iç fonksiyon mock'lanmaz)."""
import asyncio
import logging
from dataclasses import replace
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from hisar_core.errors import AppError
from modules.harness.domain import assistant as assistants
from modules.harness.domain.agent import AgentResult, Step
from modules.harness.domain.run_context import RunContext
from modules.harness.domain.subtask import narrowed
from modules.harness.services.retrieval_router import ROUTER_MAX_TOKENS, ROUTER_MESSAGE_CHARS, RetrievalRouter, parse
from modules.harness.services.run_layers import RunState
from modules.harness.services.tool_middleware import ROOT
from modules.studio.contract import RetrievalMode
from tests.modules.harness.test_agent_runner import CALLER, Limits

SECRET = "GİZLİ-TALİMAT-42"
ROUTED = replace(assistants.DOCUMENT_ASSISTANT, retrieval=RetrievalMode.ROUTED,
                 system_prompt=f"{assistants.DOCUMENT_ASSISTANT.system_prompt}\n{SECRET}")


class Gateway:
    """Model geçidinin sahtesi: verilen cevabı ya da hatayı döner, gövdeyi kaydeder."""

    def __init__(self, reply="HAYIR", *, error=None, delay=0.0):
        self.reply, self.error, self.delay, self.bodies = reply, error, delay, []

    async def complete(self, caller, body):
        self.bodies.append(body)
        await asyncio.sleep(self.delay)
        if self.error is not None:
            raise self.error
        return {"choices": [{"message": {"role": "assistant", "content": self.reply}}],
                "usage": {"prompt_tokens": 40, "completion_tokens": 2, "total_tokens": 42}}


def state(assistant=ROUTED):
    return RunState(RunContext(caller=CALLER), assistant, (), None, "deny", ROOT, "Europe/Istanbul",
                    lambda: datetime.now(UTC), 8, 30, 10000, AgentResult(answer=""))


def router(gateway, **limits):
    return RetrievalRouter(gateway, Limits(**limits), lambda role: f"model-{role}")


ASK = [{"role": "user", "content": "Yıllık izin kaç gün?"}]


@pytest.mark.parametrize("reply, search, reason", [
    ("HAYIR", False, "model"), ("Hayır.", False, "model"), ("EVET", True, "model"), ("evet", True, "model"),
    ("", True, "unparsed"), ("HAY", True, "unparsed"), ("Bilmiyorum", True, "unparsed"),
])
def test_only_a_clear_no_skips_the_search(reply, search, reason):
    decision = parse(reply)
    assert (decision.search, decision.reason) == (search, reason)


async def test_no_skips_search_with_short_toolless_call_on_the_assistants_role_and_usage_is_paid():
    gateway, r = Gateway("HAYIR"), state()
    assert await router(gateway).wants_search(r, ASK) is False
    (body,) = gateway.bodies
    assert body["max_tokens"] == ROUTER_MAX_TOKENS and body["temperature"] == 0 and "tools" not in body
    assert body["model"] == "model-strong"                       # asistanın kendi rolü (takım izni koşununki)
    assert body["metadata"]["tags"] == [f"t:{CALLER.tenant_id}:assistant:document-assistant"]
    assert SECRET not in str(body["messages"])                   # asistanın talimatı geçmez (mühürlü ajan)
    assert "Doküman asistanı" in body["messages"][0]["content"]
    assert r.result.usage["total_tokens"] == 42
    assert r.result.trace == [{"k": "route", "search": False, "reason": "model"}]


async def test_yes_searches():
    assert await router(Gateway("EVET")).wants_search(state(), ASK) is True


async def test_only_recent_user_and_assistant_messages_go_and_are_cut():
    history = [{"role": "user", "content": "eski soru"}, {"role": "assistant", "content": "eski cevap"},
               {"role": "assistant", "content": "", "hisar_injected": True, "tool_calls": []},
               {"role": "tool", "tool_call_id": "x", "content": "ARAÇ ÇIKTISI"},
               {"role": "assistant", "content": "Önceki cevap " + "a" * 900},
               {"role": "user", "content": "peki 10 yıl için?"}]
    gateway = Gateway("EVET")
    await router(gateway, retrieval_router_history_messages=2).wants_search(state(), history)
    sent = gateway.bodies[0]["messages"]
    assert [m["role"] for m in sent] == ["system", "assistant", "user"]
    assert len(sent[1]["content"]) == ROUTER_MESSAGE_CHARS and sent[2]["content"] == "peki 10 yıl için?"
    assert "ARAÇ ÇIKTISI" not in str(sent) and "eski" not in str(sent)


async def test_timeout_searches():
    r = state()
    assert await router(Gateway(delay=0.05), retrieval_router_timeout_s=0).wants_search(r, ASK) is True
    assert r.result.trace[-1] == {"k": "route", "search": True, "reason": "timeout"}


async def test_gateway_error_searches_and_is_logged(caplog):
    r = state()
    with caplog.at_level(logging.WARNING, logger="hisar.agent"):
        found = await router(Gateway(error=AppError("budget_exceeded", 429, "bütçe"))).wants_search(r, ASK)
    assert found is True and r.result.trace[-1]["reason"] == "error"
    assert any(rec.msg == "agent.retrieval_route_failed" and rec.exc_info for rec in caplog.records)


async def test_decision_log_is_contentless(caplog):
    with caplog.at_level(logging.INFO, logger="hisar.agent"):
        await router(Gateway("HAYIR")).wants_search(state(), ASK)
    (rec,) = [r for r in caplog.records if r.msg == "agent.retrieval_route"]
    assert (rec.mode, rec.search, rec.reason) == ("routed", False, "model")
    assert "izin" not in caplog.text and "HAYIR" not in caplog.text


@pytest.mark.parametrize("mode, expected", [(RetrievalMode.ALWAYS, True), (RetrievalMode.AUTO, False)])
async def test_always_and_auto_never_call_the_model(mode, expected):
    gateway = Gateway()
    assert await router(gateway).wants_search(state(replace(ROUTED, retrieval=mode)), ASK) is expected
    assert gateway.bodies == []


def test_sub_task_assistant_is_auto():
    assert narrowed(ROUTED, None).retrieval == RetrievalMode.AUTO



# --- AKK adım 3: always kipinde koruma ön kontrolü (`needs_documents`; aynı `decide`) -------------------------------
ALWAYS = replace(ROUTED, retrieval=RetrievalMode.ALWAYS)
PREFETCH = Step("search_documents", {"query": "x"}, True, None, empty=True)


def guard_state(assistant=ALWAYS, *, prefetched=True, steps=(PREFETCH,), sources=()):
    """Bitişten önceki koşu durumu: ön arama boş döndü, model araçsız metin yazdı (koruma devreye girecek)."""
    r = state(assistant)
    r.prefetched, r.toolbox = prefetched, SimpleNamespace(sources=list(sources))
    r.result.steps.extend(steps)
    return r


# BB: model kendisi aradıysa da (iki doküman okuması) bekçi sorulur; arama niyet kanıtı değil
MODEL_SEARCHED = (PREFETCH, Step("search_documents", {}, True, None, empty=True))
STEPS = pytest.mark.parametrize("steps", [(PREFETCH,), MODEL_SEARCHED], ids=["prefetch-only", "model-searched"])


@STEPS
async def test_guard_check_no_exempts_and_is_traced_with_phase(steps):
    r, gateway = guard_state(steps=steps), Gateway("HAYIR")
    assert await router(gateway).needs_documents(r, ASK) is False
    (body,) = gateway.bodies
    assert body["max_tokens"] == ROUTER_MAX_TOKENS and "tools" not in body           # aynı ön karar, aynı istem
    assert r.result.trace == [{"k": "route", "search": False, "reason": "model", "phase": "guard"}]
    assert r.result.usage["total_tokens"] == 42


@pytest.mark.parametrize("gateway, limits, reason", [
    (Gateway("EVET"), {}, "model"),
    (Gateway("Bilmiyorum"), {}, "unparsed"),
    (Gateway(delay=0.05), {"retrieval_router_timeout_s": 0}, "timeout"),
    (Gateway(error=AppError("budget_exceeded", 429, "bütçe")), {}, "error"),
])
@STEPS
async def test_guard_check_keeps_the_guard_unless_a_clear_no(gateway, limits, reason, steps):
    """(b) `EVET`, anlaşılmayan, zaman aşımı, geçit hatası: koruma kalır (güvenli yön); model kendisi aramış olsa da."""
    r = guard_state(steps=steps)
    assert await router(gateway, **limits).needs_documents(r, ASK) is True
    assert r.result.trace[-1] == {"k": "route", "search": True, "reason": reason, "phase": "guard"}


@pytest.mark.parametrize("r", [
    pytest.param(guard_state(ROUTED), id="routed"),                                                          # (d)
    pytest.param(guard_state(replace(ROUTED, retrieval=RetrievalMode.AUTO), prefetched=False), id="auto"),   # (d)
    pytest.param(guard_state(prefetched=False), id="resumed-or-recovered"),                                  # (e)
    pytest.param(guard_state(sources=["kaynak"]), id="grounded"),
    pytest.param(guard_state(steps=(PREFETCH, Step("mcp:ik:izin", {}, True, None))), id="anchored"),
])
async def test_guard_check_is_not_asked_when_the_guard_would_not_replace(r):
    gateway = Gateway("HAYIR")
    assert await router(gateway).needs_documents(r, ASK) is True
    assert gateway.bodies == [] and r.result.trace == []


async def test_guard_check_log_is_contentless_and_separate_from_routing(caplog):
    """(g) `agent.grounding_route` (mode, search, reason); RM ölçümünün `agent.retrieval_route` logu yazılmaz."""
    with caplog.at_level(logging.INFO, logger="hisar.agent"):
        await router(Gateway("HAYIR")).needs_documents(guard_state(), ASK)
    (rec,) = [r for r in caplog.records if r.msg == "agent.grounding_route"]
    assert (rec.mode, rec.search, rec.reason) == ("always", False, "model")
    assert not [r for r in caplog.records if r.msg == "agent.retrieval_route"]
    assert "izin" not in caplog.text and "HAYIR" not in caplog.text
