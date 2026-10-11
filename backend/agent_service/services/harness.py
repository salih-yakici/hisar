"""Ajan harness'i (ADR-041): LangChain Deep Agents üzerinde, Hisar kuralları middleware'de.

Döngü, durum ve araç yürütme çerçevesi Deep Agents'ın (`create_deep_agent` → LangChain `create_agent` →
LangGraph). Hisar'a özgü olan her şey `HisarMiddleware`'de:
- **araç izin listesi**: modele yalnızca bu çalıştırmaya verilen araçlar gider (çerçevenin kendi araçları —
  dosya sistemi, alt ajan, todo — açılana kadar gizli; sürüm yeni araç eklese de sızmaz),
- **tur sınırı**: `max_turns` araç turundan sonra model araçsız çağrılır, cevap vermek zorunda kalır,
- **bağlam bütçesi** ve **kullanım** (çağıranın kancalarıyla, ADR-032),
- **araç yürütme**: Hisar araçları çağıranın politikasıyla çalışır (onaylı yazma önerisi, süre sınırı, hata
  türleri, adım kaydı — ADR-021/031/040).
"""
from __future__ import annotations

from collections.abc import Awaitable, Callable, Sequence
from typing import Any

from deepagents import create_deep_agent, register_harness_profile
from deepagents.profiles import HarnessProfile
from langchain.agents.middleware import AgentMiddleware, ModelRequest, ModelResponse, ToolCallRequest
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage
from langchain_core.tools import BaseTool, StructuredTool

from agent_service.services.gateway_model import INJECTED_PREFIX, PROVIDER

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


class HisarMiddleware(AgentMiddleware):
    def __init__(self, *, allowed: Sequence[str], max_turns: int,
                 prepare: Callable[[list[BaseMessage]], list[BaseMessage]],
                 run_tool: Callable[[str, dict, str], Awaitable[str]],
                 on_response: Callable[[AIMessage], None]) -> None:
        super().__init__()
        self._allowed, self._max_turns = set(allowed), max_turns
        self._prepare, self._run_tool, self._on_response = prepare, run_tool, on_response

    def allow(self, names: Sequence[str]) -> None:
        """Çalıştırma içinde izin listesini genişlet (`arac_ara`, ADR-048): bir sonraki model turunda görünür."""
        self._allowed.update(names)

    async def awrap_model_call(self, request: ModelRequest, handler: Callable[[ModelRequest], Awaitable[ModelResponse]]
                               ) -> ModelResponse:
        rounds = _tool_rounds(request.messages)
        limited = rounds >= self._max_turns
        tools = [] if limited else [t for t in request.tools if _tool_name(t) in self._allowed]
        response = await handler(request.override(tools=tools, messages=self._prepare(list(request.messages))))
        out: list[BaseMessage] = []
        for message in response.result:
            if isinstance(message, AIMessage):
                self._on_response(message)
                if limited and message.tool_calls:        # sınırda araç istese de cevap sayılır
                    message = AIMessage(content=message.content, usage_metadata=message.usage_metadata)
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
