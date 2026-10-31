"""LangChain sohbet modeli, kendi ModelGateway portumuz üzerinden (ADR-041).

Harness (LangChain `create_agent`) modeli bu sınıftan çağırır; çağrı her zaman müşterinin
anahtarıyla, LiteLLM adaptörünün hata eşlemesi, koruma ve bütçe davranışıyla gider (ADR-009). Gövde biçimi
öncekiyle birebir: `model`, `temperature`, `messages`, `max_tokens?`, `metadata.tags`, `tools?`.
"""
from __future__ import annotations

import json
import uuid
from collections.abc import AsyncIterator, Callable, Sequence
from typing import Any

from langchain_core.callbacks import AsyncCallbackManagerForLLMRun
from langchain_core.language_models import BaseChatModel
from langchain_core.language_models.base import LangSmithParams
from langchain_core.messages import (
    AIMessage,
    AIMessageChunk,
    BaseMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)
from langchain_core.messages.ai import UsageMetadata
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult
from langchain_core.tools import BaseTool
from langchain_core.utils.function_calling import convert_to_openai_tool
from pydantic import ConfigDict

from modules.harness.domain.caller import CallerKey
from modules.harness.domain.streaming import ChunkAccumulator
from modules.harness.ports import ModelGateway

PROVIDER = "hisar"          # LangChain izlerinde sağlayıcı adı
INJECTED_PREFIX = "hisar-injected-"


class GatewayChatModel(BaseChatModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    gateway: Any                       # ModelGateway (Protocol; pydantic doğrulamasız)
    caller: CallerKey
    model_name: str                    # LiteLLM'deki ad (models.toml)
    temperature: float = 0.2
    max_tokens: int | None = None
    tags_metadata: list[str] = []      # ADR-018 kullanım etiketi
    session_id: str | None = None      # koşu kimliği (ADR-050): Langfuse izleri koşuya göre gruplanır
    end_user: str | None = None        # LiteLLM `user` (son kullanıcı ölçümü, H20 adım 8d); kiracı önekli
    on_body: Callable[[dict], None] | None = None   # gövdeyi görmek isteyen (bağlam ölçümü)

    @property
    def _llm_type(self) -> str:
        return PROVIDER

    def _get_ls_params(self, stop: list[str] | None = None, **kwargs: Any) -> LangSmithParams:
        return LangSmithParams(ls_provider=PROVIDER, ls_model_name=self.model_name, ls_model_type="chat")

    def bind_tools(self, tools: Sequence[dict | type | Callable | BaseTool], *, tool_choice: Any = None,
                   **kwargs: Any):
        choice = {"tool_choice": tool_choice} if tool_choice else {}
        return self.bind(tools=[_openai_tool(t) for t in tools], **choice, **kwargs)

    # --- gövde ------------------------------------------------------------------------------------------
    def _body(self, messages: list[BaseMessage], tools: list[dict] | None, tool_choice: Any = None) -> dict:
        body: dict = {"model": self.model_name, "temperature": self.temperature,
                      "messages": [to_openai(m) for m in messages]}
        if self.max_tokens:
            body["max_tokens"] = self.max_tokens
        body["metadata"] = {"tags": list(self.tags_metadata)}
        if self.session_id:
            body["metadata"]["session_id"] = self.session_id
        if self.end_user:
            body["user"] = self.end_user
        if tools:
            body["tools"] = tools
            if tool_choice:
                body["tool_choice"] = tool_choice
        if self.on_body is not None:
            self.on_body(body)
        return body

    def _generate(self, *args: Any, **kwargs: Any) -> ChatResult:  # pragma: no cover - yalnızca async
        raise NotImplementedError("GatewayChatModel yalnızca async çalışır")

    async def _agenerate(self, messages: list[BaseMessage], stop: list[str] | None = None,
                         run_manager: AsyncCallbackManagerForLLMRun | None = None, **kwargs: Any) -> ChatResult:
        gateway: ModelGateway = self.gateway
        response = await gateway.complete(self.caller, self._body(messages, kwargs.get("tools"),
                                                                 kwargs.get("tool_choice")))
        message = response["choices"][0]["message"]
        ai = from_openai(message)
        ai.usage_metadata = _usage(response.get("usage") or {})
        return ChatResult(generations=[ChatGeneration(message=ai)])

    async def _astream(self, messages: list[BaseMessage], stop: list[str] | None = None,
                       run_manager: AsyncCallbackManagerForLLMRun | None = None,
                       **kwargs: Any) -> AsyncIterator[ChatGenerationChunk]:
        gateway: ModelGateway = self.gateway
        acc = ChunkAccumulator()
        async for chunk in await gateway.stream_chat(self.caller, self._body(messages, kwargs.get("tools"),
                                                                                   kwargs.get("tool_choice"))):
            text = acc.feed(chunk)
            if text:
                piece = ChatGenerationChunk(message=AIMessageChunk(content=text))
                if run_manager is not None:
                    await run_manager.on_llm_new_token(text, chunk=piece)
                yield piece
        final = acc.message()
        calls = final.get("tool_calls") or []
        yield ChatGenerationChunk(message=AIMessageChunk(
            content="",
            tool_call_chunks=[{"name": c["function"]["name"], "args": c["function"].get("arguments") or "",
                               "id": c.get("id") or f"call_{i}", "index": i} for i, c in enumerate(calls)],
            usage_metadata=_usage(acc.usage)))


# --- dönüşümler (OpenAI sohbet biçimi ⇄ LangChain) ----------------------------------------------------------
def to_openai(m: BaseMessage) -> dict:
    content = m.content if isinstance(m.content, str) else "".join(
        p.get("text", "") if isinstance(p, dict) else str(p) for p in m.content)
    if isinstance(m, SystemMessage):
        return {"role": "system", "content": content}
    if isinstance(m, HumanMessage):
        return {"role": "user", "content": content}
    if isinstance(m, ToolMessage):
        return {"role": "tool", "tool_call_id": m.tool_call_id, "content": content}
    if isinstance(m, AIMessage):
        out: dict = {"role": "assistant", "content": content}
        if m.tool_calls:
            out["tool_calls"] = [{"id": c["id"], "type": "function", "function": {
                "name": c["name"], "arguments": json.dumps(c["args"], ensure_ascii=False)}} for c in m.tool_calls]
        return out
    return {"role": "user", "content": content}


def from_openai(message: dict) -> AIMessage:
    """Geçersiz argüman (JSON değil ya da nesne değil) sessizce `{}` olmaz: `invalid_tool_calls`'a gider, harness
    modelden düzeltmesini ister (ADR-050)."""
    calls, invalid = [], []
    for i, c in enumerate(message.get("tool_calls") or []):
        fn = c.get("function") or {}
        raw = fn.get("arguments")
        call_id = c.get("id") or f"call_{i}"
        try:
            args = raw if isinstance(raw, dict) else json.loads(raw or "{}")
        except json.JSONDecodeError:
            args = None
        if not isinstance(args, dict):
            invalid.append({"name": fn.get("name", ""), "args": str(raw)[:2000], "id": call_id,
                            "error": "argüman geçerli bir JSON nesnesi değil", "type": "invalid_tool_call"})
            continue
        calls.append({"name": fn.get("name", ""), "args": args, "id": call_id, "type": "tool_call"})
    return AIMessage(content=message.get("content") or "", tool_calls=calls, invalid_tool_calls=invalid)


def to_langchain(messages: list[dict]) -> list[BaseMessage]:
    """Konuşma (dict) → LangChain iletileri: kullanıcı, asistan (araç çağrısıyla), araç sonucu."""
    out: list[BaseMessage] = []
    for m in messages:
        role = m.get("role")
        if role == "user":
            out.append(HumanMessage(content=m.get("content") or ""))
        elif role == "assistant":
            message = from_openai(m)
            if m.get("hisar_injected"):           # ajanın kendi yaptığı adım (ön arama): tur sayılmaz
                # Kimlik tekil: thread'de koşular birikir, aynı kimlik LangGraph'ın ileti birleştiricisinde öncekini
                # ezerdi (H20 adım 8a)
                message.id = f"{INJECTED_PREFIX}{uuid.uuid4().hex}"
            out.append(message)
        elif role == "tool":
            out.append(ToolMessage(content=m.get("content") or "", tool_call_id=m.get("tool_call_id") or "",
                                   artifact=m.get("artifact")))     # koşu birikimleri (ön arama); modele gitmez
        elif role == "system":
            out.append(SystemMessage(content=m.get("content") or ""))
    return out


def _openai_tool(tool: Any) -> dict:
    """Araç şeması aynen (Hisar araçları özgün şemasını `metadata.openai` ile taşır)."""
    if isinstance(tool, BaseTool) and tool.metadata and "openai" in tool.metadata:
        return tool.metadata["openai"]
    if isinstance(tool, dict) and tool.get("type") == "function":
        return tool
    return convert_to_openai_tool(tool)


def _usage(raw: dict) -> UsageMetadata:
    prompt, completion = int(raw.get("prompt_tokens") or 0), int(raw.get("completion_tokens") or 0)
    return UsageMetadata(input_tokens=prompt, output_tokens=completion,
                         total_tokens=int(raw.get("total_tokens") or prompt + completion))
