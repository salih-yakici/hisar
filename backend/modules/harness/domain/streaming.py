"""OpenAI uyumlu akış parçalarını (chat.completion.chunk) tek iletiye toplar: metin ve araç çağrıları."""
from __future__ import annotations

from typing import Any

from modules.harness.domain.json_shapes import is_object


class ChunkAccumulator:
    def __init__(self) -> None:
        self._content: list[str] = []
        self._tools: dict[int, dict[str, Any]] = {}
        self.usage: dict[str, Any] = {}

    def feed(self, chunk: dict[str, Any]) -> str | None:
        """Parçayı ekler; yeni metin varsa onu döner (kullanıcıya akıtılacak kısım)."""
        if is_object(chunk.get("usage")):
            self.usage = chunk["usage"]
        text = None
        choices: list[Any] = chunk.get("choices") or []
        for choice in choices:
            delta: dict[str, Any] = choice.get("delta") or {}
            calls: list[Any] = delta.get("tool_calls") or []
            for call in calls:
                slot = self._tools.setdefault(int(call.get("index") or 0), {
                    "id": "", "type": "function", "function": {"name": "", "arguments": ""}})
                if call.get("id"):
                    slot["id"] = call["id"]
                fn: dict[str, Any] = call.get("function") or {}
                slot["function"]["name"] += fn.get("name") or ""
                slot["function"]["arguments"] += fn.get("arguments") or ""
            if delta.get("content"):
                self._content.append(delta["content"])
                text = (text or "") + delta["content"]
        return text

    def message(self) -> dict[str, Any]:
        message: dict[str, Any] = {"role": "assistant", "content": "".join(self._content) or None}
        if self._tools:
            message["tool_calls"] = [self._tools[i] for i in sorted(self._tools)]
        return message
