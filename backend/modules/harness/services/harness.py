"""Ajan harness'i (ADR-041, H20): LangChain `create_agent` (LangGraph) üzerinde, Hisar kuralları middleware'de.

Döngü, durum ve araç yürütme çerçevesi LangChain'in (`create_agent` → LangGraph). Hisar'a özgü olan her şey
`HisarMiddleware`'de:
- **araç izin listesi**: modele yalnızca bu çalıştırmaya verilen araçlar gider (model uydurduğu bir araç adını
  çağırsa da çerçeveye düşmez); `search_tools`'la açılanlar durumda,
- **tur sınırı**: `max_turns` araç turundan sonra model araçsız çağrılır, cevap vermek zorunda kalır,
- **bağlam bütçesi** ve **kullanım** (çağıranın kancalarıyla, ADR-032),
- araç yürütme ToolNode'da; kesişen kaygılar (politika, kurum kuralı, onay, adım, iz) `tool_middleware`'de (H20),
- **cevap denetimi** (ADR-050, AHD): boş cevap ya da geçersiz araç argümanında aynı istek, değişmeden, çerçevenin
  `ModelRetryMiddleware`'iyle yeniden gider (`turn_layers`); yedek model yalnız kesintide, çerçevenin
  `with_fallbacks`'iyle (`with_fallback`).
İstek durumu (tur sayısı, açılan araçlar) nesnede değil, grafiğin durumunda (`HisarState`,
ANAYASA §6.1 Ç3; DZ3 A4): checkpoint'li koşu onayda durup sürünce korunur.
"""
from __future__ import annotations

import logging
import operator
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
    ModelRetryMiddleware,
)
from langchain.agents.middleware.context_editing import TokenCounter
from langchain.agents.middleware.types import ExtendedModelResponse
from langchain_core.callbacks import AsyncCallbackHandler
from langchain_core.messages import AIMessage, AnyMessage, BaseMessage, HumanMessage, ToolMessage
from langchain_core.runnables import Runnable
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
    TURN,
    TURN_LIMIT_NOT_FINISHED,
    AnswerCheck,
    Turn,
    UnusableAnswerError,
)
from modules.harness.services.gateway_model import INJECTED_PREFIX, GatewayChatModel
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
    # `search_tools`'la açılan araçlar (ADR-048); aynı turdaki paralel aramalar birleşir
    hisar_opened: NotRequired[Annotated[list[str], operator.add]]


# Çerçevenin ara katmanı; durum türü katmana göre değişir (ör. ToolCallLimitState), liste her türü taşır
Layer = AgentMiddleware[Any, Any, Any]


class HisarMiddleware(AgentMiddleware):
    """En dış katman: turun araçları, sınırı ve koruma kipi; denemeler tükenince ya da sınırda cevabın son hâli."""
    state_schema = HisarState

    def __init__(self, *, allowed: Sequence[str], max_turns: int) -> None:
        super().__init__()
        self._allowed, self._max_turns = frozenset(allowed), max_turns

    async def abefore_agent(self, state: AgentState[Any], runtime: Runtime[None]) -> dict[str, Any] | None:
        """Yeni girdiyle başlayan koşu (onaydan devam ve kurtarma bu düğümden geçmez): durum sıfırdan."""
        return {"hisar_rounds": 0, "hisar_opened": Overwrite([])}

    async def awrap_model_call(self, request: ModelRequest, handler: Callable[[ModelRequest], Awaitable[ModelResponse]]
                               ) -> ExtendedModelResponse:
        """Durum (`HisarState`) çağrının girdisinden okunur, güncellemesi `Command` ile döner (Ç3). Yeni girdinin ilk
        model turunda (araç turu yok) koruma girdi kipi `judge` (`model_settings`, KSD K2): bir kez burada yazılır,
        yeniden denemede ve yedekte de geçerlidir; araç turları ve ara katmanın dışındaki çağrılar (özet) `skip`."""
        state: dict[str, Any] = dict(request.state)
        # Tur sınırı iletilerden sayılanla durumdakinin büyüğüyle; açılan araçlar durumdan
        rounds = max(_tool_rounds(request.messages), state.get("hisar_rounds") or 0)
        allowed = self._allowed | set(state.get("hisar_opened") or ())
        limited = rounds >= self._max_turns
        tools = [] if limited else [t for t in request.tools if _tool_name(t) in allowed]
        base = request.override(tools=tools, state=cast(AgentState[Any], {**state, TURN: Turn(limited)}))
        if not rounds:
            base = base.override(model_settings={**request.model_settings, GUARD_INPUT: GuardInputMode.JUDGE})
        try:
            response = await handler(base)
        except UnusableAnswerError:           # denemeler tükendi: yarım metin cevap sayılmaz, çağıran boşu hata sayar
            text = TURN_LIMIT_NOT_FINISHED if limited else ""
            response = ModelResponse(result=[AIMessage(content=text)])
        out = _without_calls(response.result) if limited else response.result
        asked = any(isinstance(m, AIMessage) and m.tool_calls for m in out) and not limited
        return ExtendedModelResponse(ModelResponse(result=out, structured_response=response.structured_response),
                                     Command(update={"hisar_rounds": rounds + asked}))


def _without_calls(result: list[BaseMessage]) -> list[BaseMessage]:
    """Tur sınırında araç istese de cevap sayılır: çağrı yürütülmez. Çerçevenin sonucunu yazdığı çağrı (tipli çıktı)
    kalır."""
    done = {m.tool_call_id for m in result if isinstance(m, ToolMessage)}
    return [AIMessage(content=m.content, usage_metadata=m.usage_metadata, response_metadata=m.response_metadata,
                      tool_calls=[c for c in m.tool_calls if c["id"] in done])
            if isinstance(m, AIMessage) and (m.tool_calls or m.invalid_tool_calls) else m for m in result]


def turn_layers(*, allowed: Sequence[str], max_turns: int, retries: int = 0,
                on_response: Callable[[AIMessage], None] = lambda message: None,
                on_event: Callable[[str, dict[str, Any]], None] = lambda kind, data: None) -> list[Layer]:
    """Model turunun dış katmanları, dıştan içe: Hisar kuralları → çerçevenin yeniden denemesi → cevap denetimi.
    `retries`: kullanılamaz cevapta aynı isteğin yeniden gönderilme sayısı; başka hiçbir hata yeniden denenmez.
    `on_event`: koşu izi için içeriksiz olaylar."""
    return [HisarMiddleware(allowed=allowed, max_turns=max_turns),
            ModelRetryMiddleware(max_retries=retries, retry_on=(UnusableAnswerError,), on_failure="error",
                                 initial_delay=0, backoff_factor=0, jitter=False),
            AnswerCheck(on_response, on_event)]


class _OutageNote(AsyncCallbackHandler):
    """Asıl model kesintiyle düştü: yedeğe geçildiği koşu izine nedeniyle yazılır."""

    def __init__(self, outages: tuple[type[AppError], ...], on_event: Callable[[str, dict[str, Any]], None]) -> None:
        self._outages, self._on_event = outages, on_event

    async def on_llm_error(self, error: BaseException, **kwargs: Any) -> None:
        if isinstance(error, self._outages):
            self._on_event("fallback", {"reason": error.code})


def with_fallback(model: GatewayChatModel, backup: GatewayChatModel, outages: tuple[type[AppError], ...],
                  on_event: Callable[[str, dict[str, Any]], None] = lambda kind, data: None) -> Runnable[Any, Any]:
    """Yedek model çerçevenin düzeneğiyle, yalnız kesintide (`outages`); kota, bütçe, koruma engeli ve boş cevapta
    yedeğe geçilmez. Yalnız ajana verilir: sarılı modelin `model_copy`'si değişikliği sessizce yok sayar."""
    noted = model.model_copy(update={"callbacks": [_OutageNote(outages, on_event)]})
    return noted.with_fallbacks([backup], exceptions_to_handle=outages)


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
