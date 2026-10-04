"""OpenAI uyumlu akış parçalarını (chat.completion.chunk) tek iletiye toplar: metin ve araç çağrıları."""
from __future__ import annotations


class ChunkAccumulator:
    def __init__(self) -> None:
        self._content: list[str] = []
        self._tools: dict[int, dict] = {}
        self.usage: dict = {}

    def feed(self, chunk: dict) -> str | None:
        """Parçayı ekler; yeni metin varsa onu döner (kullanıcıya akıtılacak kısım)."""
        if isinstance(chunk.get("usage"), dict):
            self.usage = chunk["usage"]
        text = None
        for choice in chunk.get("choices") or []:
            delta = choice.get("delta") or {}
            for call in delta.get("tool_calls") or []:
                slot = self._tools.setdefault(int(call.get("index") or 0), {
                    "id": "", "type": "function", "function": {"name": "", "arguments": ""}})
                if call.get("id"):
                    slot["id"] = call["id"]
                fn = call.get("function") or {}
                slot["function"]["name"] += fn.get("name") or ""
                slot["function"]["arguments"] += fn.get("arguments") or ""
            if delta.get("content"):
                self._content.append(delta["content"])
                text = (text or "") + delta["content"]
        return text

    def message(self) -> dict:
        message: dict = {"role": "assistant", "content": "".join(self._content) or None}
        if self._tools:
            message["tool_calls"] = [self._tools[i] for i in sorted(self._tools)]
        return message
