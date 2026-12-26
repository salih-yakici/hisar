"""Ajan harness'i (ADR-041, H20): LangChain `create_agent` (LangGraph) üzerinde, Hisar kuralları middleware'de.

Döngü, durum ve araç yürütme çerçevesi LangChain'in (`create_agent` → LangGraph). Hisar'a özgü olan her şey
`HisarMiddleware`'de:
- **araç izin listesi**: modele yalnızca bu çalıştırmaya verilen araçlar gider (model uydurduğu bir araç adını
  çağırsa da çerçeveye düşmez); `search_tools`'la açılanlar durumda,
- **tur sınırı**: `max_turns` araç turundan sonra model araçsız çağrılır, cevap vermek zorunda kalır,
- **bağlam bütçesi** ve **kullanım** (çağıranın kancalarıyla, ADR-032),
- araç yürütme ToolNode'da; kesişen kaygılar (politika, kurum kuralı, onay, adım, iz) `tool_middleware`'de (H20),
- **cevap denetimi** (ADR-050): boş cevap ya da geçersiz araç argümanı aynı turda düzeltme ipucuyla yeniden istenir;
  denemeler tükenir ya da model geçidi düşerse bir kez yedek model denenir.
İstek durumu (tur sayısı, yedek model kararı, açılan araçlar) nesnede değil, grafiğin durumunda (`HisarState`,
ANAYASA §6.1 Ç3; DZ3 A4): checkpoint'li koşu onayda durup sürünce korunur.
"""
from __future__ import annotations

import logging
import operator
import time
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from typing import Annotated, Any, NotRequired, Protocol, cast

from langchain import agents
from langchain.agents.middleware import (
    AgentMiddleware,
    AgentState,
    ClearToolUsesEdit,
    ContextEditingMiddleware,
    ModelRequest,
    ModelResponse,
)
from langchain.agents.middleware.context_editing import TokenCounter
from langchain.agents.middleware.types import ExtendedModelResponse
from langchain_core.messages import AIMessage, AnyMessage, BaseMessage, HumanMessage, ToolMessage
from langchain_core.tools import BaseTool, InjectedToolCallId, StructuredTool
from langgraph.runtime import Runtime
from langgraph.types import Command, Overwrite
from pydantic import BaseModel

from hisar_core.errors import AppError, Shared
from hisar_core.json_values import as_object, is_object
from modules.guard.contract import GuardInputMode
from modules.harness.domain.caller import GUARD_INPUT
from modules.harness.domain.context import CONTEXT_TOO_LONG_MESSAGE
from modules.harness.services.answer_checks import (
    HINT_NOTE,
    HINTS,
    WRITE_CLAIMS,
    attempted_write,
    honest_answer,
    produced_file,
    response_problem,
    unknown_write,
)
from modules.harness.services.gateway_model import INJECTED_PREFIX
from modules.harness.services.token_budget import TOKEN_COUNTER, compact_tool_results

log = logging.getLogger("hisar.agent")


def hisar_tool(schema: dict[str, Any], run: Callable[[dict[str, Any]], Awaitable[str]]) -> BaseTool:
    """OpenAI araç şeması → LangChain aracı; ToolNode `run(argümanlar)` ile yürütür (H20 adım 2). Şema aynen
    modele gider (`metadata.openai`); argümanlar olduğu gibi geçer (şema doğrulamasını bağlı sistem yapar)."""
    fn = schema["function"]

    async def _call(**args: Any) -> str:
        return await run(args)

    return StructuredTool(name=fn["name"], description=fn.get("description") or "",
                          args_schema=fn.get("parameters") or {"type": "object", "properties": {}},
                          coroutine=_call, metadata={"openai": schema})


def tool_schema(tool: BaseTool) -> dict[str, Any]:
    """`hisar_tool`'un taşıdığı özgün OpenAI araç şeması (`metadata.openai`)."""
    return (tool.metadata or {})["openai"]


class _DelegateArgs(BaseModel):
    """Alt asistan aracının girdisi; çağrı kimliği ToolNode'dan (alt çalıştırmanın thread'i ondan türetilir)."""
    # Model çıktısı (dış sınır): tür aracın içinde doğrulanır, şema doğrulaması hatayı modele yanlış anlatırdı
    assistant: Any = ""
    question: Any = ""
    tool_call_id: Annotated[str, InjectedToolCallId]


class _SearchArgs(BaseModel):
    """`search_tools` girdisi (ADR-048); çağrı kimliği ToolNode'dan (açılan araçlar `Command` ile duruma yazılır)."""
    query: Any = ""
    tool_call_id: Annotated[str, InjectedToolCallId]


class _SubTaskArgs(BaseModel):
    """`sub_task` girdisi (AM3); tür aracın içinde doğrulanır, çağrı kimliği ToolNode'dan."""
    skill: Any = ""
    task: Any = ""
    expected_output: Any = ""
    tool_call_id: Annotated[str, InjectedToolCallId]


def delegate_tool(schema: dict[str, Any], run: Callable[[dict[str, Any], str], Awaitable[str | ToolMessage]], *,
                  subtask: bool = False) -> BaseTool:
    """`ask_assistant` (ADR-047), `sub_task` (AM3): şema aynen modele, çağrı kimliği enjekte (`InjectedToolCallId`).
    Alt koşunun sonucu araç iletisidir (`marked_message`): yürütülmüş (YI K6) ve sonucu bilinmeyen (CY) yazma işaretli,
    yazma yoksa işaretsiz; düz metin yalnız başlatılamayan çağrının sonucu. Çerçeve iletiyi aynen geçirir."""
    fn = schema["function"]

    async def _call(tool_call_id: str, **args: Any) -> str | ToolMessage:
        return await run(args, tool_call_id)

    return StructuredTool(name=fn["name"], description=fn.get("description") or "",
                          args_schema=_SubTaskArgs if subtask else _DelegateArgs,
                          coroutine=_call, metadata={"openai": schema})


def search_tool(schema: dict[str, Any],
                run: Callable[[dict[str, Any], str], Awaitable[str | Command[Any]]]) -> BaseTool:
    """`search_tools` (ADR-048): şema aynen modele; sonuç `Command` ise açılan araçlar duruma yazılır."""
    fn = schema["function"]

    async def _call(tool_call_id: str, **args: Any) -> str | Command[Any]:
        return await run(args, tool_call_id)

    return StructuredTool(name=fn["name"], description=fn.get("description") or "", args_schema=_SearchArgs,
                          coroutine=_call, metadata={"openai": schema})


class HisarState(AgentState):
    """Koşunun Hisar durumu (Ç3; DZ3 A4): checkpoint'te, onaydan devamda korunur; yeni girdiyle başlayan koşuda
    `before_agent` sıfırlar (thread'in önceki koşusundan taşınmaz)."""
    # Görülen araç turu: bağlam özeti (AM2) eski turları özet iletisine katlayınca iletilerden sayım eksik kalır
    hisar_rounds: NotRequired[int]
    hisar_fallback: NotRequired[bool]                                   # yedek modele geçildi (ADR-050)
    # `search_tools`'la açılan araçlar (ADR-048); aynı turdaki paralel aramalar birleşir
    hisar_opened: NotRequired[Annotated[list[str], operator.add]]


# Model geçidinin geçici hataları: yedek model bir kez denenir (ADR-050)
TRANSIENT = frozenset({"gateway_unavailable", "model_timeout"})


# Çerçevenin ara katmanı; durum türü katmana göre değişir (ör. ToolCallLimitState), liste her türü taşır
Layer = AgentMiddleware[Any, Any, Any]


def _before_question(messages: list[AnyMessage], notes: list[HumanMessage]) -> list[AnyMessage]:
    """Yeniden deneme ipucu son `HumanMessage`'ın hemen önüne (KSD A; ekler gibi "son sorudan önce"); istekte
    kullanıcı iletisi yoksa başa. Araç turunda da: `[…, ipucu, soru, assistant(araç), tool]`. Koruma "son kullanıcı
    iletisi" olarak ipucunu değil soruyu yargılar. Saat notu yok: saat `current_time` aracıyla (KSD2 K4)."""
    if not notes:
        return messages
    at = next((i for i in range(len(messages) - 1, -1, -1) if isinstance(messages[i], HumanMessage)), 0)
    return [*messages[:at], *notes, *messages[at:]]


class HisarMiddleware(AgentMiddleware):
    state_schema = HisarState

    def __init__(self, *, allowed: Sequence[str], max_turns: int,
                 on_response: Callable[[AIMessage], None], retries: int = 0, fallback: Any = None,
                 on_event: Callable[[str, dict[str, Any]], None] = lambda kind, data: None,
                 proposed: Callable[[], bool] = lambda: False, write_tools: Sequence[str] = ()) -> None:
        """`retries`: kullanılamaz cevapta aynı turun yeniden istenme sayısı; `fallback`: yedek model (yoksa
        denenmez); `on_event`: koşu izi için içeriksiz olaylar (model turu, yeniden deneme, yedek); `proposed`: bu
        koşuda onaya sunulmuş yazma işlemi var mı (varsa onay istemek sahte değil); `write_tools`: koşunun yazma
        araçları — boşsa yazma yolu yok, onay ve yazma iddiası denetlenmez (YI).
        Yeni girdinin ilk model turunda (araç turu yok; yeniden deneme ve yedek model dahil) koruma girdi kipi `judge`
        (`model_settings`, KSD K2); araç turları ve ara katmanın dışındaki çağrılar (yönlendirme, özet) `skip`."""
        super().__init__()
        self._allowed, self._max_turns = frozenset(allowed), max_turns
        self._on_response = on_response
        self._retries, self._fallback, self._on_event = retries, fallback, on_event
        self._proposed, self._write_path = proposed, bool(write_tools)

    async def abefore_agent(self, state: AgentState[Any], runtime: Runtime[None]) -> dict[str, Any] | None:
        """Yeni girdiyle başlayan koşu (onaydan devam ve kurtarma bu düğümden geçmez): durum sıfırdan."""
        return {"hisar_rounds": 0, "hisar_fallback": False, "hisar_opened": Overwrite([])}

    async def awrap_model_call(self, request: ModelRequest, handler: Callable[[ModelRequest], Awaitable[ModelResponse]]
                               ) -> ExtendedModelResponse:
        """Durum (`HisarState`) çağrının girdisinden okunur, güncellemesi `Command` ile döner (Ç3)."""
        state = request.state
        # Tur sınırı iletilerden sayılanla durumdakinin büyüğüyle; yedek karar ve açılan araçlar durumdan
        rounds = max(_tool_rounds(request.messages), state.get("hisar_rounds") or 0)
        fallback_used = bool(state.get("hisar_fallback"))
        allowed = self._allowed | set(state.get("hisar_opened") or ())
        seen = rounds
        limited = rounds >= self._max_turns
        tools = [] if limited else [t for t in request.tools if _tool_name(t) in allowed]
        messages = list(request.messages)
        base = request.override(tools=tools, messages=messages)
        if not rounds:            # girdi kipi (KSD K2, ADR-104 ek 4): yeni girdinin ilk turu, bütün denemeler `judge`
            base = base.override(model_settings={**request.model_settings, GUARD_INPUT: GuardInputMode.JUDGE})
        attempt, hint, unknown = 0, None, unknown_write(request.messages)
        while True:               # ipucu sorunun hemen önüne: […, ipucu, soru]
            req = base if hint is None else base.override(messages=_before_question(messages, [
                HumanMessage(content=HINT_NOTE + hint, id=f"{INJECTED_PREFIX}hint-{attempt}")]))
            if fallback_used:
                req = req.override(model=self._fallback)
            started = time.monotonic()
            try:
                response = await handler(req)
            except AppError as exc:
                if exc.code in TRANSIENT and self._fallback is not None and not fallback_used:
                    fallback_used = True
                    self._on_event("fallback", {"reason": exc.code})
                    continue
                raise
            last, problem = self._observe(response, request, started, limited=limited, fallback_used=fallback_used)
            if problem is None:
                if last is not None and last.tool_calls and not limited:
                    seen = rounds + 1
                break
            if (limited and problem == "fabricated_write") or (unknown and problem in WRITE_CLAIMS):
                break       # sınırda araç yok: yeniden deneme kart üretemez (YI); bilinmeyen yazma yinelenmez (CY)
            if attempt < self._retries:
                attempt += 1
                self._on_event("retry", {"reason": problem})
            elif self._fallback is not None and not fallback_used:
                fallback_used = True
                self._on_event("fallback", {"reason": problem})
            else:
                break                                     # çağıran boş cevabı dürüstçe hata sayar
            hint = HINTS[problem]
        out = _cleaned(response.result, last, problem, limited=limited, unknown=unknown)
        return ExtendedModelResponse(ModelResponse(result=out, structured_response=response.structured_response),
                                     Command(update={"hisar_rounds": seen, "hisar_fallback": fallback_used}))

    def _observe(self, response: ModelResponse, request: ModelRequest, started: float, *, limited: bool,
                 fallback_used: bool) -> tuple[AIMessage | None, str | None]:
        """Kullanım ve olay kaydı; cevabın sorunu (yoksa None)."""
        last = next((m for m in reversed(response.result) if isinstance(m, AIMessage)), None)
        for message in response.result:
            if isinstance(message, AIMessage):
                self._on_response(message)            # yeniden denemelerin token'ı da sayılır
        usage = (last.usage_metadata or {}) if last is not None else {}
        # Sonucu bilinmeyen yazmada (CY) iddia, yazma yolu bu koşuda kapalı olsa da denetlenir (alt asistan yazmıştı)
        unknown = unknown_write(request.messages)
        problem = response_problem(last, limited=limited, file_made=produced_file(request.messages),
                                   write_path=self._write_path or unknown,
                                   wrote=self._write_path and not unknown and (
                                       self._proposed() or attempted_write(request.messages)))
        self._on_event("model", {"ms": int((time.monotonic() - started) * 1000),
                                 "tokens": int(usage.get("total_tokens") or 0), "fallback": fallback_used,
                                 "tools": len(last.tool_calls) if last is not None else 0,
                                 **({"problem": problem} if problem else {})})
        return last, problem


def _cleaned(result: list[BaseMessage], last: AIMessage | None, problem: str | None, *,
             limited: bool, unknown: bool) -> list[BaseMessage]:
    honest = honest_answer(problem, unknown=unknown)
    out: list[BaseMessage] = []
    for message in result:
        if isinstance(message, AIMessage) and honest is not None and message is last:
            # denemeler tükendi: sahte bağlantı / onay isteği / yazma iddiası kullanıcıya gitmez, dürüst ileti gider
            message = AIMessage(content=honest, usage_metadata=message.usage_metadata)
        elif isinstance(message, AIMessage) and (limited and message.tool_calls or message.invalid_tool_calls):
            # sınırda araç istese de cevap sayılır; geçersiz çağrı yürütülmez
            message = AIMessage(content=message.content, usage_metadata=message.usage_metadata,
                                tool_calls=[] if limited else message.tool_calls)
        out.append(message)
    return out


@dataclass
class BudgetEdit:
    """Bağlam bütçesi (ADR-032) çerçevenin `ContextEditingMiddleware`'i içinde (`ContextEdit`, H20 adım 4): bütçe
    aşılırsa en eski araç çıktıları başvurulu yer tutucuya (BG; tamamı durumda, `read_tool_result` ile okunur),
    **sığana kadar** ya da `step` verilmişse kademe katı kadar (toplu kesme, BG: kesilen küme yalnızca kademe aşılınca
    değişir, önek önbelleği korunur). Son tur (son `AIMessage`'tan sonraki araç iletileri) sığıyorsa korunur;
    sığmıyorsa en son araç iletisi hariç ondan da bütçeye sığana kadar kesilir (BGD sürüm 2); yine sığmazsa
    `context_too_long`.
    Hazır `ClearToolUsesEdit` `clear_at_least` yalnızca alt sınırdır, bütçeyi tutturmaz; bu düzenleme ikisini de tutar.
    `on_measure`: modele giden konuşmanın tahmini (token)."""
    room: int
    on_measure: Callable[[int], None] = lambda used: None
    step: int = 0

    def apply(self, messages: list[AnyMessage], *, count_tokens: TokenCounter) -> None:
        convo, compacted = compact_tool_results(messages, self.room, self.step)
        used = TOKEN_COUNTER(convo)
        if used > self.room:
            raise AppError.shared(Shared.CONTEXT_TOO_LONG, CONTEXT_TOO_LONG_MESSAGE)
        self.on_measure(used)
        if compacted:
            messages[:] = convo
            log.info("agent.tool_results_compacted", extra={"count": compacted})


def context_budget(room: int, on_measure: Callable[[int], None],
                   pages: ClearToolUsesEdit | None = None, step: int = 0) -> ContextEditingMiddleware:
    """`pages`: bütçeden önce eski tarayıcı sonuçlarını silen hazır düzenleme. `step`: toplu kesmenin kademesi
    (`room − etkin özet eşiği`; özet katmanı yoksa 0, sığacak kadar)."""
    return ContextEditingMiddleware(edits=[*([pages] if pages else []), BudgetEdit(room, on_measure, step)],
                                    token_counter=TOKEN_COUNTER)


class _AgentFactory(Protocol):
    """`create_agent` aşırı yüklemelerinde kütüphanenin yazmadığı tip parametresi var (`BaseCheckpointSaver`; dış
    kütüphane tip sınırı)."""
    def create_agent(self, model: Any, tools: list[BaseTool], **options: Any) -> Any: ...


def build_agent(model: Any, tools: Sequence[BaseTool], system_prompt: str,
                middleware: AgentMiddleware | Sequence[AgentMiddleware], checkpointer: Any = None,
                context_schema: type | None = None, response_format: Any = None):
    """Ara katmanlar dıştan içe (HisarMiddleware, araç katmanları). `checkpointer` yalnızca kesintili çalıştırmada
    (onaylı yazma, ADR-044); yoksa durum saklanmaz. `context_schema`: çalıştırma bağlamının tipi (`runtime.context`,
    Ç3)."""
    layers = [middleware] if isinstance(middleware, AgentMiddleware) else list(middleware)
    return cast(_AgentFactory, agents).create_agent(
        model, list(tools), system_prompt=system_prompt, middleware=layers, checkpointer=checkpointer,
        context_schema=context_schema, response_format=response_format)


def _tool_name(tool: Any) -> str | None:
    if isinstance(tool, BaseTool):
        return tool.name
    if is_object(tool):
        name = as_object(tool.get("function")).get("name") or tool.get("name")
        return name if isinstance(name, str) else None
    return getattr(tool, "name", None)


def _tool_rounds(messages: Sequence[BaseMessage]) -> int:
    """Son kullanıcı iletisinden bu yana modelin araç turları; ajanın kendi adımları (ön arama) sayılmaz. Durumdan
    hesaplanır: onaydan sonra devam eden çalıştırmada da doğru (ADR-044)."""
    rounds = 0
    for m in reversed(messages):
        if isinstance(m, HumanMessage):
            break
        if isinstance(m, AIMessage) and m.tool_calls and not (m.id or "").startswith(INJECTED_PREFIX):
            rounds += 1
    return rounds
