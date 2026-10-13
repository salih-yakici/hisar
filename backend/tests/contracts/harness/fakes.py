"""harness `Runs` sahtesi (ANAYASA §9) ve sözleşme testinin senaryosu. Senaryo bir kez yazılır: sahte onu doğrudan
oynatır, HTTP tarafında agent-service'in koşucusu yerine o oynatılır (tel biçimi gerçek kodlayıcıyla)."""
from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass, field

from langgraph_sdk.schema import StreamPart

from hisar_core.errors import AppError


@dataclass(frozen=True)
class Scene:
    answer: str = ""
    deltas: tuple[str, ...] = ()
    steps: tuple[dict, ...] = ()
    hisar: dict = field(default_factory=dict)
    usage: dict | None = None
    fail: AppError | None = None          # koşu başlamadan
    break_after: int | None = None        # bu kadar metin parçasından sonra akış hatası
    break_error: AppError | None = None


def scene(messages: list[dict], context: dict, command: dict | None) -> Scene:
    last = str(messages[-1]["content"]) if messages else ""
    hisar_base = {"context_keys": sorted(context)}
    if command and isinstance(command.get("resume"), dict):
        r = command["resume"]
        status = "approved" if r.get("decision") == "approve" else "rejected"
        return Scene("Tamam.", ("Tamam.",), (), hisar_base | {"action": {"id": r.get("action_id"), "status": status}},
                     {"prompt_tokens": 1, "completion_tokens": 1})
    if last == "meşgul":
        return Scene(fail=AppError("agent_busy", 429, "Eşzamanlı asistan sınırı dolu"))
    if last == "yarıda":
        return Scene(deltas=("Bir",), break_after=1, break_error=AppError("model_timeout", 504, "Model yanıt vermedi"))
    step = {"type": "step", "tool": "search_documents", "ok": True, "arguments": {"query": last}}
    return Scene("Merhaba!", ("Mer", "haba!"), (step,),
                 hisar_base | {"sources": [], "steps": [{"tool": "search_documents", "arguments": {"query": last},
                                                         "ok": True}]},
                 {"prompt_tokens": 3, "completion_tokens": 2})


class FakeRuns:
    """`Runs`: senaryoyu oynatır; çağrıları `calls`'a yazar."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, str, list[dict], dict, dict | None]] = []

    def _scene(self, key, assistant_id, messages, context, command) -> Scene:
        self.calls.append((key, assistant_id, messages, dict(context), command))
        if not assistant_id.startswith("assistant:"):
            raise AppError("assistant_not_found", 404, "Asistan bulunamadı")
        s = scene(messages, dict(context), command)
        if s.fail is not None:
            raise s.fail
        return s

    async def wait(self, key, assistant_id, messages, context, command=None):
        s = self._scene(key, assistant_id, messages, context, command)
        if s.break_error is not None:
            raise s.break_error
        return {"messages": [{"type": "ai", "content": s.answer}], "hisar": s.hisar, "usage": s.usage}

    async def stream(self, key, assistant_id, messages, context, command=None) -> AsyncIterator[StreamPart]:
        s = self._scene(key, assistant_id, messages, context, command)
        yield StreamPart("metadata", {"run_id": "sahte"})
        for i, d in enumerate(s.deltas):
            if s.break_after is not None and i == s.break_after:
                break
            yield StreamPart("messages", [{"type": "AIMessageChunk", "content": d, "id": "m"}, {}])
        if s.break_error is not None:
            yield StreamPart("error", {"error": s.break_error.code, "message": s.break_error.message})
            yield StreamPart("end", None)
            return
        for step in s.steps:
            yield StreamPart("custom", step)
        yield StreamPart("values", {"messages": [{"type": "ai", "content": s.answer}], "hisar": s.hisar,
                                    "usage": s.usage})
        yield StreamPart("end", None)
