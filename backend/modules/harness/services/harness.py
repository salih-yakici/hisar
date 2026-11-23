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
import re
import time
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from datetime import datetime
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
from modules.harness.domain.context import CONTEXT_TOO_LONG_MESSAGE
from modules.harness.domain.prompt import time_note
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


def delegate_tool(schema: dict[str, Any], run: Callable[[dict[str, Any], str], Awaitable[str]], *,
                  subtask: bool = False) -> BaseTool:
    """`ask_assistant` (ADR-047), `sub_task` (AM3): şema aynen modele, çağrı kimliği enjekte (`InjectedToolCallId`)."""
    fn = schema["function"]

    async def _call(tool_call_id: str, **args: Any) -> str:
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
# İpucu kullanıcı iletisi biçiminde gider: model onu kullanıcının sözü sanıp özür diliyordu (ölçüm 2026-10-31)
_HINT_NOTE = "[Sistem notu, kullanıcı yazmadı. Özür dileme, bu nottan söz etme; doğrudan cevap ver.] "
_HINTS = {
    "empty": "Önceki cevabın boştu. Gerekiyorsa uygun aracı çağır; değilse kullanıcıya Türkçe, kısa bir cevap yaz.",
    "invalid_args": "Önceki araç çağrının argümanı geçerli bir JSON nesnesi değildi. Aracı şemasına uygun, geçerli "
                    "JSON argümanla yeniden çağır.",
    "empty_final": "Araç kullanma hakkın bitti. Elindeki bilgilerle kullanıcıya Türkçe, kısa bir cevap yaz; bilgi "
                   "yetmiyorsa bunu söyle.",
    "fabricated_approval": "Önceki cevabında kullanıcıdan onay istedin ama hiçbir yazma aracı çağırmadın; onay kartı "
                           "yalnızca araç çağrısıyla oluşur. Değişiklik gerekiyorsa uygun yazma aracını gerekli "
                           "argümanlarla şimdi çağır; gerekmiyorsa onay isteme, kullanıcıya kısa bir cevap yaz.",
    "fabricated_file": "Önceki cevabında dosya bağlantısı verdin ama bu konuşmada hiçbir dosya üretilmedi. Dosya ya da "
                       "hesap gerekiyorsa önce run_code ile işi yap ve dosyayı output/ klasörüne yaz; aracın yoksa "
                       "dosya verdiğini söyleme, sonucu metin olarak yaz.",
}
# SB: model aracı çağırmadan dosya "teslim ettiğini" yazarsa (yerel modelde görüldü, 2026-10-16) kullanıcıya sahte
# bağlantı gitmez. Teslim edilen dosyalar cevaptan bağımsız, koşu bitince indirme olarak sunulur (ADR-042).
# Tur sınırında model denemelere rağmen boş döndü (ölçüm 2026-10-31): kullanıcı boş ekran görmez
TURN_LIMIT_NOT_FINISHED = "Araç kullanma hakkım doldu ve işi tamamlayamadım. İsteği daraltıp yeniden deneyebilirsin."
FILE_NOT_PRODUCED = ("Dosyayı üretemedim: kod çalıştırma adımı tamamlanmadı, bu yüzden indirilecek bir dosya yok. "
                     "İsteğini tekrar gönderir misin?")
_FILE_LINK = re.compile(r"(?<!\w)output/"
                        r"|\]\((?!\s*https?://)[^)\s]*\.(?:xlsx|xls|csv|pdf|docx|pptx|png|jpe?g|zip|json|txt|md)\s*\)",
                        re.IGNORECASE)
# Yolsuz teslim iddiası (TB1, e2e 2026-10-20: "Bu verileri bir Excel dosyasına koydum. İşte Excel dosyası:" — yol
# yok, dosya yok). Birinci tekil geçmiş zamanla teslim ya da "işte / ekte … dosya"; öneri ("Excel'e koyabilirsin") ve
# yüklenen dosyayı anlatmak ("Excel dosyasında üç sayfa var") eşleşmez.
_DELIVERY = re.compile(
    r"\b(?:işte|ekte)\s+[^.\n]{0,30}\b(?:excel|pdf|word|csv|xlsx|docx|pptx|rapor|tablo|dosya)"
    r"|\b(?:excel|pdf|word|csv|xlsx|docx|pptx|rapor|tablo|dosya)\w*\s+(?:\w+\s+){0,3}?"
    r"(?:koydum|aktardım|kaydettim|hazırladım|oluşturdum|ürettim|yazdım|ekledim)\b"
    r"|\b(?:indirebilir(?:sin|siniz)|indirmek için)\b"
    r"|\bhere(?:'s| is) (?:the|your) [^.\n]{0,20}\b(?:file|report|spreadsheet|excel|pdf)\b"
    r"|\bi(?:'ve| have) (?:created|prepared|generated|saved|exported) [^.\n]{0,30}"
    r"\b(?:file|report|spreadsheet|excel|pdf)\b",
    re.IGNORECASE)
_FILE_TOOLS = frozenset({"run_code", "write_file"})
# Yazma işlemi onaya alınınca sistemin yazdığı cevap (engine); model geçmişten bunu kopyalayıp aracı çağırmadan
# "onay bekliyor" deyince kart oluşmuyordu (sunucu, Jira asistanı, 2026-10-18: 22 çıktı token = bu cümle)
AWAITING_APPROVAL = "Bu işlem için onayın gerekiyor; aşağıdaki karttan onayla ya da vazgeç."
APPROVAL_NOT_PROPOSED = ("İşlemi onaya sunamadım: yazma adımı oluşmadı, bu yüzden onaylanacak bir kart yok. "
                         "İsteğini tekrar yazar mısın?")
_APPROVAL_CLAIM = re.compile(r"aşağıdaki kart|karttan onayla|onay(?:ın|ınız) gerekiyor|onay(?:ını|ınızı) bekl"
                             r"|onay(?:ına|ınıza) sun", re.IGNORECASE)


_HONEST = {"fabricated_file": FILE_NOT_PRODUCED, "fabricated_approval": APPROVAL_NOT_PROPOSED,
           "empty_final": TURN_LIMIT_NOT_FINISHED}


def claims_file(text: str) -> bool:
    """Cevap bir dosya teslimi iddia ediyor mu: teslim klasörü `output/` (bağlantıda, kodda ya da metinde — aracı
    çağırmadan kodu cevaba yazmak da görüldü, 2026-10-16), göreli dosya uzantılı markdown bağlantısı ya da yolsuz
    teslim cümlesi ("İşte Excel dosyası:", "PDF'i hazırladım", "indirebilirsin")."""
    return bool(_FILE_LINK.search(text) or _DELIVERY.search(text))


def claims_approval(text: str) -> bool:
    """Cevap kullanıcıdan onay istiyor mu (sistemin onay cümlesinin kopyası ya da benzeri). Gerçek öneride model
    metin yazmaz: koşu araç adımında durur, cümleyi sistem ekler; onaydan sonraki "oluşturuldu" cevabı eşleşmez."""
    return bool(_APPROVAL_CLAIM.search(text))


def produced_file(messages: Sequence[BaseMessage]) -> bool:
    """Bu koşuda dosya üretebilecek başarılı bir adım var mı (kod çalıştırma ya da dosya yazma)."""
    return any(isinstance(m, ToolMessage) and m.name in _FILE_TOOLS and m.status != "error" for m in messages)


def response_problem(message: AIMessage | None, *, limited: bool, file_made: bool = True,
                     proposed: bool = False) -> str | None:
    """Modelin cevabı kullanılabilir mi: boş (metin yok, araç çağrısı yok), geçersiz araç argümanı ya da üretilmemiş
    dosyaya bağlantı (`file_made`: bu koşuda dosya üreten başarılı adım var mı)."""
    if message is None:
        return "empty"
    text = _text(message)
    fabricated = not message.tool_calls and not file_made and claims_file(text)
    if limited:                                        # sınırda araç çağrıları atılır: yalnızca metin sayılır
        return "fabricated_file" if fabricated else None if text.strip() else "empty_final"
    if message.invalid_tool_calls:
        return "invalid_args"
    if fabricated:
        return "fabricated_file"
    if not message.tool_calls and not proposed and claims_approval(text):
        return "fabricated_approval"
    return None if text.strip() or message.tool_calls else "empty"


def _text(message: AIMessage) -> str:
    return message.content if isinstance(message.content, str) else "".join(
        str(p.get("text", "")) if is_object(p) else str(p) for p in message.content)


# Çerçevenin ara katmanı; durum türü katmana göre değişir (ör. ToolCallLimitState), liste her türü taşır
Layer = AgentMiddleware[Any, Any, Any]


class HisarMiddleware(AgentMiddleware):
    state_schema = HisarState

    def __init__(self, *, allowed: Sequence[str], max_turns: int,
                 on_response: Callable[[AIMessage], None], retries: int = 0, fallback: Any = None,
                 on_event: Callable[[str, dict[str, Any]], None] = lambda kind, data: None,
                 proposed: Callable[[], bool] = lambda: False, now: Callable[[], datetime] | None = None) -> None:
        """`retries`: kullanılamaz cevapta aynı turun yeniden istenme sayısı; `fallback`: yedek model (yoksa
        denenmez); `on_event`: koşu izi için içeriksiz olaylar (model turu, yeniden deneme, yedek); `proposed`: bu
        koşuda onaya sunulmuş yazma işlemi var mı (varsa onay istemek sahte değil); `now`: verilirse her model
        çağrısına saat notu eklenir, duruma yazılmaz."""
        super().__init__()
        self._allowed, self._max_turns = frozenset(allowed), max_turns
        self._on_response = on_response
        self._retries, self._fallback, self._on_event = retries, fallback, on_event
        self._proposed, self._now = proposed, now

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
        if self._now is not None:
            messages.append(HumanMessage(content=time_note(self._now()), id=f"{INJECTED_PREFIX}time"))
        base = request.override(tools=tools, messages=messages)
        attempt, hint = 0, None
        while True:
            req = base if hint is None else base.override(
                messages=[*messages, HumanMessage(content=_HINT_NOTE + hint, id=f"{INJECTED_PREFIX}hint-{attempt}")])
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
            if attempt < self._retries:
                attempt += 1
                self._on_event("retry", {"reason": problem})
            elif self._fallback is not None and not fallback_used:
                fallback_used = True
                self._on_event("fallback", {"reason": problem})
            else:
                break                                     # çağıran boş cevabı dürüstçe hata sayar
            hint = _HINTS[problem]
        out = _cleaned(response.result, last, problem, limited=limited)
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
        problem = response_problem(last, limited=limited, file_made=produced_file(request.messages),
                                   proposed=self._proposed())
        self._on_event("model", {"ms": int((time.monotonic() - started) * 1000),
                                 "tokens": int(usage.get("total_tokens") or 0), "fallback": fallback_used,
                                 "tools": len(last.tool_calls) if last is not None else 0,
                                 **({"problem": problem} if problem else {})})
        return last, problem


def _cleaned(result: list[BaseMessage], last: AIMessage | None, problem: str | None, *,
             limited: bool) -> list[BaseMessage]:
    out: list[BaseMessage] = []
    for message in result:
        if isinstance(message, AIMessage) and problem in _HONEST and message is last:
            # denemeler tükendi: sahte bağlantı / sahte onay isteği kullanıcıya gitmez, dürüst ileti gider
            message = AIMessage(content=_HONEST[problem], usage_metadata=message.usage_metadata)
        elif isinstance(message, AIMessage) and (limited and message.tool_calls or message.invalid_tool_calls):
            # sınırda araç istese de cevap sayılır; geçersiz çağrı yürütülmez
            message = AIMessage(content=message.content, usage_metadata=message.usage_metadata,
                                tool_calls=[] if limited else message.tool_calls)
        out.append(message)
    return out


@dataclass
class BudgetEdit:
    """Bağlam bütçesi (ADR-032) çerçevenin `ContextEditingMiddleware`'i içinde (`ContextEdit`, H20 adım 4): bütçe
    aşılırsa en eski araç çıktıları (sonuncusu hariç) yer tutucuya, **sığana kadar**; yine sığmazsa
    `context_too_long`. Hazır `ClearToolUsesEdit` aşımda sonuncusu dışındakilerin hepsini siler (daha az bağlam);
    bugünkü davranış bu düzenlemeyle korunur. `on_measure`: modele giden konuşmanın tahmini (token)."""
    room: int
    on_measure: Callable[[int], None] = lambda used: None

    def apply(self, messages: list[AnyMessage], *, count_tokens: TokenCounter) -> None:
        convo, compacted = compact_tool_results(messages, self.room)
        used = TOKEN_COUNTER(convo)
        if used > self.room:
            raise AppError.shared(Shared.CONTEXT_TOO_LONG, CONTEXT_TOO_LONG_MESSAGE)
        self.on_measure(used)
        if compacted:
            messages[:] = convo
            log.info("agent.tool_results_compacted", extra={"count": compacted})


def context_budget(room: int, on_measure: Callable[[int], None],
                   pages: ClearToolUsesEdit | None = None) -> ContextEditingMiddleware:
    """`pages`: bütçeden önce eski tarayıcı sonuçlarını silen hazır düzenleme."""
    return ContextEditingMiddleware(edits=[*([pages] if pages else []), BudgetEdit(room, on_measure)],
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
