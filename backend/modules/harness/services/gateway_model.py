"""LangChain sohbet modeli, kendi ModelGateway portumuz üzerinden (ADR-041).

Harness (LangChain `create_agent`) modeli bu sınıftan çağırır; çağrı her zaman müşterinin
anahtarıyla, LiteLLM adaptörünün hata eşlemesi, koruma ve bütçe davranışıyla gider (ADR-009). Gövde biçimi
öncekiyle birebir: `model`, `temperature`, `messages`, `max_tokens?`, asistanın gelişmiş örnekleme değerleri
(`model_kwargs`, düz alan: `top_k` …), düşünme seviyesi (`reasoning_effort?`, RE), `metadata.tags`, `tools?`.
Düşünme metni (`reasoning_content` / `reasoning`) okunmaz: cevaba, akışa ve geçmişe girmez (RE, K3).
"""
from __future__ import annotations

import json
import uuid
from collections.abc import AsyncIterator, Callable, Sequence
from dataclasses import replace
from typing import Any

from langchain_core.callbacks import AsyncCallbackManagerForLLMRun
from langchain_core.language_models import BaseChatModel
from langchain_core.language_models.base import LangSmithParams
from langchain_core.messages import (
    AIMessage,
    AIMessageChunk,
    BaseMessage,
    HumanMessage,
    InvalidToolCall,
    SystemMessage,
    ToolCall,
    ToolMessage,
)
from langchain_core.messages.ai import UsageMetadata
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult
from langchain_core.runnables import Runnable
from langchain_core.tools import BaseTool
from langchain_core.utils.function_calling import convert_to_openai_tool
from pydantic import ConfigDict

from hisar_core.json_values import as_object, is_object
from modules.guard.contract import GuardInputMode
from modules.harness.domain.caller import GUARD_INPUT, CallerKey
from modules.harness.domain.streaming import ChunkAccumulator
from modules.harness.ports import ModelGateway
from modules.inference.contract import ReasoningEffort

PROVIDER = "hisar"          # LangChain izlerinde sağlayıcı adı
INJECTED_PREFIX = "hisar-injected-"
MODEL_NAME = "model_name"   # cevabı veren modelin adı (`response_metadata`): yedek buradan anlaşılır; dışarı çıkmaz


class GatewayChatModel(BaseChatModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    gateway: Any                       # ModelGateway (Protocol; pydantic doğrulamasız)
    caller: CallerKey
    model_name: str                    # LiteLLM'deki ad (models.toml)
    temperature: float = 0.2
    max_tokens: int | None = None
    # Asistanın gelişmiş örnekleme değerleri (MAY; adı LangChain'deki gibi), `clean_sampling`'den geçmiş: ad kapalı
    # listeden (`SamplingName`), gövdeye düz alan; LiteLLM `openai/` sağlayıcısı OpenAI dışı adı `extra_body`'ye taşır
    model_kwargs: dict[str, float | int] = {}
    # Düşünme seviyesi (RE): yalnızca ana koşu ve planlayıcı modelinde, rolün listesiyle temizlenmiş; None → alan
    # gönderilmez (sunucu varsayılanı). Kopyalar (özet, yedek) bunu açıkça boşaltır
    reasoning_effort: ReasoningEffort | None = None
    # Model resim alır (GR; models.toml `vision`). Almayan modele resim gitmez, yer tutucusu metinde kalır. Yedekte ve
    # kopyalarda kendi yeteneğiyle açıkça yazılır
    images: bool = False
    tags_metadata: list[str] = []      # ADR-018 kullanım etiketi
    session_id: str | None = None      # koşu kimliği (ADR-050): Langfuse izleri koşuya göre gruplanır
    end_user: str | None = None        # LiteLLM `user` (son kullanıcı ölçümü, H20 adım 8d); kiracı önekli
    on_body: Callable[[dict[str, Any]], None] | None = None   # gövdeyi görmek isteyen (bağlam ölçümü)

    @property
    def _llm_type(self) -> str:
        return PROVIDER

    def _get_ls_params(self, stop: list[str] | None = None, **kwargs: Any) -> LangSmithParams:
        return LangSmithParams(ls_provider=PROVIDER, ls_model_name=self.model_name, ls_model_type="chat")

    def bind_tools(self, tools: Sequence[dict[str, Any] | type | Callable[..., Any] | BaseTool], *,
                   tool_choice: Any = None, **kwargs: Any) -> Runnable[Any, AIMessage]:
        """Dönüş türü çalışma anında okunur: `with_fallbacks` araçları yedeğe de bu türe bakarak bağlar."""
        return self.bind(tools=[_openai_tool(t) for t in tools], **kwargs)

    # --- gövde ------------------------------------------------------------------------------------------
    def _body(self, messages: list[BaseMessage], tools: list[dict[str, Any]] | None) -> dict[str, Any]:
        body: dict[str, Any] = {"model": self.model_name, "temperature": self.temperature,
                      "messages": [to_openai(m, images=self.images) for m in messages]}
        if self.max_tokens:
            body["max_tokens"] = self.max_tokens
        body.update(self.model_kwargs)
        if self.reasoning_effort is not None:
            body["reasoning_effort"] = str(self.reasoning_effort)
        metadata: dict[str, object] = {"tags": list(self.tags_metadata)}
        if self.session_id:
            metadata["session_id"] = self.session_id
        body["metadata"] = metadata
        if self.end_user:
            body["user"] = self.end_user
        if tools:
            body["tools"] = tools
        if self.on_body is not None:
            self.on_body(body)
        return body

    def _caller(self, settings: dict[str, Any]) -> CallerKey:
        """Çağrı başı girdi kipi (`GUARD_INPUT`, `ModelRequest.model_settings`) çağıranın koruma seçimine uygulanır,
        gövdeye yazılmaz (KSD K2). Koruma seçimi yoksa (düz model) ya da ayar yoksa çağıran aynen."""
        mode = settings.get(GUARD_INPUT)
        if self.caller.guard is None or mode is None:
            return self.caller
        return replace(self.caller, guard=replace(self.caller.guard, input=GuardInputMode(mode)))

    def _generate(self, *args: Any, **kwargs: Any) -> ChatResult:  # pragma: no cover - yalnızca async
        raise NotImplementedError("GatewayChatModel yalnızca async çalışır")

    async def _agenerate(self, messages: list[BaseMessage], stop: list[str] | None = None,
                         run_manager: AsyncCallbackManagerForLLMRun | None = None, **kwargs: Any) -> ChatResult:
        gateway: ModelGateway = self.gateway
        response = await gateway.complete(self._caller(kwargs), self._body(messages, kwargs.get("tools")))
        message = response["choices"][0]["message"]
        ai = _answer(message, messages)
        ai.usage_metadata = _usage(response.get("usage") or {})
        ai.response_metadata = {MODEL_NAME: self.model_name}
        return ChatResult(generations=[ChatGeneration(message=ai)])

    async def _astream(self, messages: list[BaseMessage], stop: list[str] | None = None,
                       run_manager: AsyncCallbackManagerForLLMRun | None = None,
                       **kwargs: Any) -> AsyncIterator[ChatGenerationChunk]:
        gateway: ModelGateway = self.gateway
        acc = ChunkAccumulator()
        async for chunk in await gateway.stream_chat(self._caller(kwargs), self._body(messages, kwargs.get("tools"))):
            text = acc.feed(chunk)
            if text:
                piece = ChatGenerationChunk(message=AIMessageChunk(content=text))
                if run_manager is not None:
                    await run_manager.on_llm_new_token(text, chunk=piece)
                yield piece
        ai = _answer(acc.message(), messages)
        # Çerçeve parçadaki yarım JSON'u onarıp çalıştırır (`parse_partial_json`); geçersiz argüman bu yüzden JSON
        # dizgesi olarak konur, çerçeve onu `invalid_tool_calls`'a ayırır ve argüman orada tırnaklı görünür (ADR-050).
        calls = [*ai.tool_calls, *ai.invalid_tool_calls]          # biri hep boş (`_answer`)
        # İletinin son parçası çerçevenin alanıyla işaretli (`chunk_position="last"`): akış iletinin bittiğini ve araç
        # çağrısıyla bitip bitmediğini buradan okur (RM, ilk araç turunda metni tutma)
        yield ChatGenerationChunk(message=AIMessageChunk(
            content="",
            tool_call_chunks=[{"name": c["name"], "args": json.dumps(c["args"]), "id": c["id"], "index": i}
                              for i, c in enumerate(calls)],
            usage_metadata=_usage(acc.usage), response_metadata={MODEL_NAME: self.model_name}, chunk_position="last"))


# --- dönüşümler (OpenAI sohbet biçimi ⇄ LangChain) ----------------------------------------------------------
def to_openai(m: BaseMessage, *, images: bool = False) -> dict[str, Any]:
    """Parça dizisi düz metne katlanır; yalnızca kullanıcı iletisindeki resim parçası (resim ara katmanının eklediği,
    GR) resim alan modelde (`images`) parça dizisi olarak kalır. Araç, asistan ve sistem iletisinde resim gitmez."""
    if images and isinstance(m, HumanMessage) and isinstance(m.content, list) and any(_image(p) for p in m.content):
        return {"role": "user", "content": [
            {"type": "image_url", "image_url": {"url": str(as_object(as_object(p).get("image_url")).get("url"))}}
            if _image(p) else {"type": "text", "text": str(as_object(p).get("text", "")) if is_object(p) else str(p)}
            for p in m.content]}
    content = m.content if isinstance(m.content, str) else "".join(
        str(p.get("text", "")) if is_object(p) else str(p) for p in m.content)
    if isinstance(m, SystemMessage):
        return {"role": "system", "content": content}
    if isinstance(m, HumanMessage):
        return {"role": "user", "content": content}
    if isinstance(m, ToolMessage):
        return {"role": "tool", "tool_call_id": m.tool_call_id, "content": content}
    if isinstance(m, AIMessage):
        out: dict[str, Any] = {"role": "assistant", "content": content}
        if m.tool_calls:
            out["tool_calls"] = [{"id": c["id"], "type": "function", "function": {
                "name": c["name"], "arguments": json.dumps(c["args"], ensure_ascii=False)}} for c in m.tool_calls]
        return out
    return {"role": "user", "content": content}


def answered_by(message: AIMessage) -> str | None:
    """Cevabı veren modelin LiteLLM'deki adı; ajanın kendi yazdığı iletide None."""
    return message.response_metadata.get(MODEL_NAME)


def _call_ids(messages: Sequence[BaseMessage]) -> set[str]:
    """Konuşmada geçmiş çağrı kimlikleri."""
    return {c["id"] for m in messages if isinstance(m, AIMessage) for c in (*m.tool_calls, *m.invalid_tool_calls)
            if c["id"]}


def _call_id(call: dict[str, Any], used: set[str]) -> str:
    """Modelin çağrı kimliği; vermediyse ya da konuşmada geçmiş bir kimliği (`used`) yinelediyse tekil kimlik (CY):
    işlem kaydı thread'de çağrı kimliğiyle tekildir, yinelenen kimlik yeni işlemi eskisi sanırdı."""
    call_id = str(call.get("id") or "")
    if not call_id or call_id in used:
        call_id = f"call_{uuid.uuid4().hex}"
    used.add(call_id)
    return call_id


def from_openai(message: dict[str, Any], used: set[str] | None = None) -> AIMessage:
    """Geçersiz argüman (JSON değil ya da nesne değil) sessizce `{}` olmaz: `invalid_tool_calls`'a gider, harness
    modelden düzeltmesini ister (ADR-050)."""
    calls: list[ToolCall] = []
    invalid: list[InvalidToolCall] = []
    used = set() if used is None else used
    for c in message.get("tool_calls") or ():
        fn: dict[str, Any] = c.get("function") or {}
        raw = fn.get("arguments")
        call_id = _call_id(c, used)
        try:
            args = raw if is_object(raw) else json.loads(raw or "{}")
        except json.JSONDecodeError:
            args = None
        if not is_object(args):
            invalid.append({"name": fn.get("name", ""), "args": str(raw)[:2000], "id": call_id,
                            "error": "argüman geçerli bir JSON nesnesi değil", "type": "invalid_tool_call"})
            continue
        calls.append({"name": fn.get("name", ""), "args": args, "id": call_id, "type": "tool_call"})
    return AIMessage(content=message.get("content") or "", tool_calls=calls, invalid_tool_calls=invalid)


def _answer(message: dict[str, Any], history: Sequence[BaseMessage]) -> AIMessage:
    """Modelin yeni cevabı, akışlı ve akışsız yolda aynı: çağrılardan birinin argümanı geçersizse hiçbiri çalışmaz,
    sağlam olanlar da `invalid_tool_calls`'a gider (AHD). Konuşma geçmişi buradan geçmez (`to_langchain`)."""
    ai = from_openai(message, _call_ids(history))
    if ai.invalid_tool_calls:
        ai.invalid_tool_calls += [InvalidToolCall(
            name=c["name"], args=json.dumps(c["args"], ensure_ascii=False), id=c["id"], type="invalid_tool_call",
            error="iletideki başka bir çağrının argümanı geçersiz") for c in ai.tool_calls]
        ai.tool_calls = []
    return ai


def to_langchain(messages: list[dict[str, Any]]) -> list[BaseMessage]:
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


def _image(part: object) -> bool:
    return is_object(part) and part.get("type") == "image_url" and is_object(part.get("image_url"))


def _openai_tool(tool: Any) -> dict[str, Any]:
    """Araç şeması aynen (Hisar araçları özgün şemasını `metadata.openai` ile taşır)."""
    if isinstance(tool, BaseTool) and tool.metadata and "openai" in tool.metadata:
        return tool.metadata["openai"]
    if is_object(tool) and tool.get("type") == "function":
        return tool
    return convert_to_openai_tool(tool)


def _usage(raw: dict[str, Any]) -> UsageMetadata:
    prompt, completion = int(raw.get("prompt_tokens") or 0), int(raw.get("completion_tokens") or 0)
    return UsageMetadata(input_tokens=prompt, output_tokens=completion,
                         total_tokens=int(raw.get("total_tokens") or prompt + completion))
