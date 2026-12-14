"""Arama kipi (RM, docs/07 › Arama kipi): ilk turda doküman araması yapılsın mı. `always` her ilk turda ön arama,
`auto` hiç (model döngüde araç çağrısıyla karar verir), `routed` kısa bir ön kararla (LangGraph "routing" deseni:
aynı model, tek kelime EVET / HAYIR). Belirsizlik, zaman aşımı ve geçit hatası aramaya düşer (güvenli yön = bugünkü
davranış). İçerik loglanmaz; kararın kendisi (`mode`, `search`, `reason`) loglanır ve koşu izine yazılır.

Aynı ön karar always kipinde kaynak korumasının ön kontrolüdür (AKK, docs/07 › Kaynaksız cevap): ön arama koşmuşken
koruma sabit "bulunamadı" verecekse, model kendisi aramış olsa da önce sorulur (`needs_documents`; modelin araması
niyet kanıtı değil, BB). İstem ve kısıtlar aynı."""
from __future__ import annotations

import asyncio
import logging
import re
import uuid
from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import Any, Literal

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage

from hisar_core.errors import AppError
from hisar_core.limits import Limit
from modules.harness.domain.assistant import agent_id
from modules.harness.domain.grounding import ungrounded
from modules.harness.ports import ModelGateway, TenantLimits
from modules.harness.services.gateway_model import GatewayChatModel
from modules.harness.services.run_layers import ROUTER_SOURCE, RunState
from modules.harness.services.run_result import add_usage, trace_event
from modules.studio.contract import RetrievalMode

log = logging.getLogger("hisar.agent")
ROUTER_MAX_TOKENS = 3           # tek kelime; modelin düşünme kipi kapalı olmalı (docs/07; yoksa her karar `unparsed`)
ROUTER_MESSAGE_CHARS = 500      # iletinin yönlendiriciye giden son kısmı (ön aramanın sorgu ölçüsü)
NO_SEARCH = "HAYIR"
SEARCH = "EVET"
ROUTER_PROMPT = """Sen "{name}" adlı kurum asistanının ön kontrolcüsüsün. Kullanıcının son iletisine cevap vermek \
için kurumun dokümanlarında arama gerekip gerekmediğine karar ver.
- Kurum, kural, süre, tutar, süreç, kişi ya da bir doküman hakkında bilgi isteyen her ileti (önceki cevaba dayanan \
takip soruları dahil): EVET.
- Yalnızca selamlaşma, teşekkür, hal hatır, bilgi istemeyen kısa sohbet, önceki cevabı yeniden biçimlendirme ya da \
kuruma özgü bilgi gerektirmeyen genel yazma isteği: HAYIR.
- Emin değilsen: EVET.
Yalnızca tek kelime yaz: EVET ya da HAYIR."""

Reason = Literal["model", "timeout", "error", "unparsed"]


@dataclass(frozen=True)
class RouteDecision:
    search: bool
    reason: Reason


def parse(answer: str) -> RouteDecision:
    """İlk kelime tam olarak HAYIR ise arama yok; EVET arama; başka her şey (boş, kesik, anlaşılmaz) arama."""
    words = re.findall(r"\w+", answer.upper())
    first = words[0] if words else ""
    if first in (NO_SEARCH, SEARCH):
        return RouteDecision(first == SEARCH, "model")
    return RouteDecision(True, "unparsed")


def router_messages(name: str, messages: list[dict[str, Any]], keep: int) -> list[BaseMessage]:
    """Talimat (asistanın adı; asistanın kendi talimatı geçmez — mühürlü ajanda sızma yolu yok) ve son `keep` kullanıcı
    / asistan iletisi, her biri son `ROUTER_MESSAGE_CHARS` karakter; araç iletileri ve ajanın kendi adımları gitmez."""
    said = [m for m in messages if m.get("role") in ("user", "assistant") and not m.get("hisar_injected")
            and isinstance(m.get("content"), str) and m["content"].strip()]
    turns: list[BaseMessage] = [
        HumanMessage(m["content"][-ROUTER_MESSAGE_CHARS:]) if m["role"] == "user"
        else AIMessage(m["content"][-ROUTER_MESSAGE_CHARS:]) for m in said[-keep:]]
    return [SystemMessage(ROUTER_PROMPT.replace("{name}", name)), *turns]


class RetrievalRouter:
    """Kipin yürütmesi tek yerde: motorun ön arama aşaması (`RunPreparation.prefetch`) ve bitişten önceki koruma ön
    kontrolü (`AgentEngine.run`) aynı örnekten sorar."""

    def __init__(self, models: ModelGateway, limits: TenantLimits, model_name: Callable[[str], str]) -> None:
        self._models, self._limits, self._model_name = models, limits, model_name

    async def wants_search(self, r: RunState, messages: list[dict[str, Any]]) -> bool:
        """Ön arama yapılsın mı (arama aracı olan, sürmeyen koşuda çağrılır)."""
        mode = r.assistant.retrieval
        if mode == RetrievalMode.ALWAYS:
            return True
        if mode == RetrievalMode.AUTO:
            return False
        decision = await self.decide(r, messages)
        trace_event(r.result, "route", {"search": decision.search, "reason": decision.reason})
        log.info("agent.retrieval_route", extra={"mode": str(mode), "search": decision.search,
                                                  "reason": decision.reason})
        return decision.search

    async def needs_documents(self, r: RunState, messages: list[dict[str, Any]]) -> bool:
        """Kaynak koruması ön kontrolü (AKK): cevabın dokümana dayanması gerekiyor mu. Yalnızca always kipinde, ajanın
        ön araması koşmuşken ve koruma bugünkü koşullarla devreye girecekken sorulur; model kendisi aramış / okumuş
        olsa da (biçim ya da yazma isteğinde de arayabilir; arama niyet kanıtı değil, BB). Başka her durumda çağrısız
        `True`. Yalnızca açık `HAYIR` muaf tutar; `EVET`, zaman aşımı, hata ve anlaşılmayan cevap korumayı bırakır
        (güvenli yön). Ön arama onay devamı ve kurtarmada koşmaz."""
        result = r.result
        if r.assistant.retrieval != RetrievalMode.ALWAYS or not r.prefetched \
                or not ungrounded(r.assistant, result.steps, r.toolbox.sources, attached=r.attached,
                                  decided=result.decision is not None, needs_documents=True):
            return True
        decision = await self.decide(r, messages)
        trace_event(result, "route", {"search": decision.search, "reason": decision.reason, "phase": "guard"})
        log.info("agent.grounding_route", extra={"mode": str(r.assistant.retrieval), "search": decision.search,
                                                  "reason": decision.reason})
        return decision.search

    async def decide(self, r: RunState, messages: list[dict[str, Any]]) -> RouteDecision:
        """Kısa model çağrısı: asistanın kendi rolü (takım izni koşununkiyle aynı), müşterinin anahtarı, araçsız."""
        ctx, tenant = r.ctx, r.ctx.caller.tenant_id
        model = GatewayChatModel(gateway=self._models, caller=replace(ctx.caller, guard=r.assistant.guard),
                                 model_name=self._model_name(r.assistant.model), temperature=0,
                                 max_tokens=ROUTER_MAX_TOKENS,
                                 tags_metadata=[f"t:{tenant}:{agent_id(r.assistant.slug)}"],     # ADR-018 etiketi
                                 session_id=str(ctx.run_id or uuid.uuid4()),
                                 end_user=f"t:{tenant}:{ctx.end_user}" if ctx.end_user else None)
        keep = await self._limits.get(tenant, Limit.RETRIEVAL_ROUTER_HISTORY_MESSAGES)
        timeout = await self._limits.get(tenant, Limit.RETRIEVAL_ROUTER_TIMEOUT_S)
        try:
            # Akış işareti: alt asistanın ön kararı üst koşunun akışına düşerse kullanıcıya akmaz (`stream_graph`)
            reply = await asyncio.wait_for(model.ainvoke(router_messages(r.assistant.name, messages, keep),
                                                         config={"metadata": {"lc_source": ROUTER_SOURCE}}),
                                           timeout=timeout)
        except TimeoutError:
            return RouteDecision(True, "timeout")
        except AppError:
            # Bütçe / izin hatası da buraya düşer: arama yapılır, ana çağrı aynı hatayı yeniden verir
            log.warning("agent.retrieval_route_failed", exc_info=True)
            return RouteDecision(True, "error")
        add_usage(r.result, reply)             # kurum öder: koşunun kullanımına eklenir
        return parse(reply.content if isinstance(reply.content, str) else "")
