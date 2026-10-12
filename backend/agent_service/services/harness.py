"""Ajan harness'i (ADR-041): LangChain Deep Agents üzerinde, Hisar kuralları middleware'de.

Döngü, durum ve araç yürütme çerçevesi Deep Agents'ın (`create_deep_agent` → LangChain `create_agent` →
LangGraph). Hisar'a özgü olan her şey `HisarMiddleware`'de:
- **araç izin listesi**: modele yalnızca bu çalıştırmaya verilen araçlar gider (çerçevenin kendi araçları —
  dosya sistemi, alt ajan, todo — açılana kadar gizli; sürüm yeni araç eklese de sızmaz),
- **tur sınırı**: `max_turns` araç turundan sonra model araçsız çağrılır, cevap vermek zorunda kalır,
- **bağlam bütçesi** ve **kullanım** (çağıranın kancalarıyla, ADR-032),
- **araç yürütme**: Hisar araçları çağıranın politikasıyla çalışır (onaylı yazma önerisi, süre sınırı, hata
  türleri, adım kaydı — ADR-021/031/040),
- **cevap denetimi** (ADR-050): boş cevap ya da geçersiz araç argümanı aynı turda düzeltme ipucuyla yeniden istenir;
  denemeler tükenir ya da model geçidi düşerse bir kez yedek model denenir.
"""
from __future__ import annotations

import time
from collections.abc import Awaitable, Callable, Sequence
from typing import Any

from deepagents import create_deep_agent, register_harness_profile
from deepagents.profiles import HarnessProfile
from langchain.agents.middleware import AgentMiddleware, ModelRequest, ModelResponse, ToolCallRequest
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage
from langchain_core.tools import BaseTool, StructuredTool

from agent_service.services.gateway_model import INJECTED_PREFIX, PROVIDER
from hisar_core.errors import AppError

# Çerçevenin araçları H0'da kapalı (docs/19 §9): dosya sistemi H5 (sandbox), alt ajan H7, todo H1 sonrası.
# Asıl koruma izin listesi (HisarMiddleware); profil Deep Agents'ın İngilizce varsayılan talimatını da kaldırır.
_FRAMEWORK_TOOLS = frozenset({"ls", "read_file", "write_file", "edit_file", "delete", "glob", "grep", "execute",
                              "task", "write_todos"})
register_harness_profile(PROVIDER, HarnessProfile(
    base_system_prompt="", excluded_tools=_FRAMEWORK_TOOLS,
    excluded_middleware=frozenset({"SummarizationMiddleware"})))   # bağlam bütçesi bizde (ADR-032)


def hisar_tool(schema: dict) -> BaseTool:
    """OpenAI araç şeması → LangChain aracı. Şema aynen modele gider (`metadata.openai`); yürütme
    HisarMiddleware'de, bu nesnenin kendisi hiç çağrılmaz."""
    fn = schema["function"]

    async def _never(**_: Any) -> str:          # pragma: no cover - middleware çağrıyı kendisi yürütür
        raise RuntimeError("Hisar aracı middleware dışında çalıştırılamaz")

    return StructuredTool(name=fn["name"], description=fn.get("description") or "",
                          args_schema=fn.get("parameters") or {"type": "object", "properties": {}},
                          coroutine=_never, metadata={"openai": schema})


# Model geçidinin geçici hataları: yedek model bir kez denenir (ADR-050)
TRANSIENT = frozenset({"gateway_unavailable", "model_timeout"})
_HINTS = {
    "empty": "Önceki cevabın boştu. Gerekiyorsa uygun aracı çağır; değilse kullanıcıya Türkçe, kısa bir cevap yaz.",
    "invalid_args": "Önceki araç çağrının argümanı geçerli bir JSON nesnesi değildi. Aracı şemasına uygun, geçerli "
                    "JSON argümanla yeniden çağır.",
    "empty_final": "Araç kullanma hakkın bitti. Elindeki bilgilerle kullanıcıya Türkçe, kısa bir cevap yaz; bilgi "
                   "yetmiyorsa bunu söyle.",
}


def response_problem(message: AIMessage | None, limited: bool) -> str | None:
    """Modelin cevabı kullanılabilir mi: boş (metin yok, araç çağrısı yok) ya da geçersiz araç argümanı."""
    if message is None:
        return "empty"
    text = message.content if isinstance(message.content, str) else "".join(
        p.get("text", "") if isinstance(p, dict) else str(p) for p in message.content)
    if limited:                                        # sınırda araç çağrıları atılır: yalnızca metin sayılır
        return None if text.strip() else "empty_final"
    if message.invalid_tool_calls:
        return "invalid_args"
    return None if text.strip() or message.tool_calls else "empty"


class HisarMiddleware(AgentMiddleware):
    def __init__(self, *, allowed: Sequence[str], max_turns: int,
                 prepare: Callable[[list[BaseMessage]], list[BaseMessage]],
                 run_tool: Callable[[str, dict, str], Awaitable[str]],
                 on_response: Callable[[AIMessage], None], retries: int = 0, fallback: Any = None,
                 on_event: Callable[[str, dict], None] = lambda kind, data: None) -> None:
        """`retries`: kullanılamaz cevapta aynı turun yeniden istenme sayısı; `fallback`: yedek model (yoksa
        denenmez); `on_event`: koşu izi için içeriksiz olaylar (model turu, yeniden deneme, yedek)."""
        super().__init__()
        self._allowed, self._max_turns = set(allowed), max_turns
        self._prepare, self._run_tool, self._on_response = prepare, run_tool, on_response
        self._retries, self._fallback, self._on_event = retries, fallback, on_event
        self.fallback_used = False

    def allow(self, names: Sequence[str]) -> None:
        """Çalıştırma içinde izin listesini genişlet (`arac_ara`, ADR-048): bir sonraki model turunda görünür."""
        self._allowed.update(names)

    async def awrap_model_call(self, request: ModelRequest, handler: Callable[[ModelRequest], Awaitable[ModelResponse]]
                               ) -> ModelResponse:
        rounds = _tool_rounds(request.messages)
        limited = rounds >= self._max_turns
        tools = [] if limited else [t for t in request.tools if _tool_name(t) in self._allowed]
        messages = self._prepare(list(request.messages))
        base = request.override(tools=tools, messages=messages)
        attempt, hint = 0, None
        while True:
            req = base if hint is None else base.override(
                messages=[*messages, HumanMessage(content=hint, id=f"{INJECTED_PREFIX}hint-{attempt}")])
            if self.fallback_used:
                req = req.override(model=self._fallback)
            started = time.monotonic()
            try:
                response = await handler(req)
            except AppError as exc:
                if exc.code in TRANSIENT and self._fallback is not None and not self.fallback_used:
                    self.fallback_used = True
                    self._on_event("fallback", {"reason": exc.code})
                    continue
                raise
            last = next((m for m in reversed(response.result) if isinstance(m, AIMessage)), None)
            for message in response.result:
                if isinstance(message, AIMessage):
                    self._on_response(message)            # yeniden denemelerin token'ı da sayılır
            usage = (last.usage_metadata or {}) if last is not None else {}
            problem = response_problem(last, limited)
            self._on_event("model", {"ms": int((time.monotonic() - started) * 1000),
                                     "tokens": int(usage.get("total_tokens") or 0), "fallback": self.fallback_used,
                                     "tools": len(last.tool_calls) if last is not None else 0,
                                     **({"problem": problem} if problem else {})})
            if problem is None:
                break
            if attempt < self._retries:
                attempt += 1
                self._on_event("retry", {"reason": problem})
            elif self._fallback is not None and not self.fallback_used:
                self.fallback_used = True
                self._on_event("fallback", {"reason": problem})
            else:
                break                                     # çağıran boş cevabı dürüstçe hata sayar
            hint = _HINTS[problem]
        out: list[BaseMessage] = []
        for message in response.result:
            if isinstance(message, AIMessage) and (limited and message.tool_calls or message.invalid_tool_calls):
                # sınırda araç istese de cevap sayılır; geçersiz çağrı yürütülmez
                message = AIMessage(content=message.content, usage_metadata=message.usage_metadata,
                                    tool_calls=[] if limited else message.tool_calls)
            out.append(message)
        return ModelResponse(result=out, structured_response=response.structured_response)

    async def awrap_tool_call(self, request: ToolCallRequest,
                              handler: Callable[[ToolCallRequest], Awaitable[Any]]) -> Any:
        # H0: çerçevenin kendi araçları kapalı; listede olmayan araç (model uydurdu) da Hisar yürütücüsüne gider ve
        # "bilinmeyen araç" adımı olarak kaydedilir (çağrı hiçbir zaman çerçeveye düşmez)
        call = request.tool_call
        content = await self._run_tool(call["name"], dict(call.get("args") or {}), str(call.get("id") or ""))
        return ToolMessage(content=content, tool_call_id=call["id"], name=call["name"])


def build_agent(model: Any, tools: Sequence[BaseTool], system_prompt: str, middleware: AgentMiddleware,
                checkpointer: Any = None):
    """`checkpointer` yalnızca kesintili çalıştırmada (onaylı yazma, ADR-044); yoksa durum saklanmaz."""
    return create_deep_agent(model, list(tools), system_prompt=system_prompt, middleware=[middleware],
                             checkpointer=checkpointer)


def _tool_name(tool: Any) -> str | None:
    if isinstance(tool, BaseTool):
        return tool.name
    if isinstance(tool, dict):
        return (tool.get("function") or {}).get("name") or tool.get("name")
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
