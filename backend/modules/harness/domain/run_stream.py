"""Koşu çıktısının iki tel biçimi (HS adım 4c). Koşucu olayları bir kez üretir; biçim yalnızca kodlamadadır:

- **OpenAI** (`/v1/chat/completions`, müşteri API'si): `chat.completion.chunk`; adım `hisar` uzantısında, son parçada
  `metadata` (yetkili cevap `answer`).
- **Agent Protocol** (`/runs/wait`, `/runs/stream`, portalın iç taşıması; LangGraph sunucusunun biçimi): `metadata`,
  `messages` (metin parçası), `custom` (adım), `values` (son durum), `error`, `end` olayları.
"""
from __future__ import annotations

import json
import time
import uuid
from collections.abc import AsyncIterator
from typing import Any, Protocol

from hisar_core.errors import AppError
from hisar_core.json_values import is_object
from modules.harness.domain.assistant import AGENT_ID_PREFIXES


def values(completion: dict[str, Any], answer: str | None = None) -> dict[str, Any]:
    """Koşunun son durumu (Agent Protocol `values`, sözleşmede `RunValues`)."""
    content = answer if answer is not None else completion["choices"][0]["message"].get("content") or ""
    return {"messages": [{"type": "ai", "content": content}], "hisar": completion.get("metadata") or {},
            "usage": completion.get("usage")}


class Encoder(Protocol):
    def start(self) -> bytes: ...
    def delta(self, text: str) -> bytes: ...
    def step(self, item: dict[str, Any]) -> bytes: ...
    def done(self, completion: dict[str, Any], answer: str) -> bytes: ...
    def error(self, error: dict[str, Any]) -> bytes: ...
    def end(self) -> bytes: ...


def _data(payload: object) -> bytes:
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n".encode()


class OpenAIChunks:
    def __init__(self, model: str) -> None:
        self._base = {"id": f"chatcmpl-hisar-{uuid.uuid4().hex}", "object": "chat.completion.chunk",
                      "created": int(time.time()), "model": model}

    def _chunk(self, delta: dict[str, Any], finish: str | None = None, **extra: object) -> bytes:
        return _data(self._base | {"choices": [{"index": 0, "delta": delta, "finish_reason": finish}]} | extra)

    def start(self) -> bytes:
        return self._chunk({"role": "assistant"})

    def delta(self, text: str) -> bytes:
        return self._chunk({"content": text})

    def step(self, item: dict[str, Any]) -> bytes:
        return self._chunk({}, hisar=item)

    def done(self, completion: dict[str, Any], answer: str) -> bytes:
        return self._chunk({}, "stop", usage=completion["usage"], metadata=completion["metadata"] | {"answer": answer})

    def error(self, error: dict[str, Any]) -> bytes:
        return _data({"error": error})

    def end(self) -> bytes:
        return b"data: [DONE]\n\n"


def chunk_payloads(raw: bytes) -> list[dict[str, Any]]:
    """`OpenAIChunks` parçalarının JSON gövdeleri (çalıştırma API'si kendi olaylarına çevirir)."""
    out: list[dict[str, Any]] = []
    for line in raw.decode("utf-8", errors="replace").splitlines():
        if line.startswith("data: ") and line[6:].strip() != "[DONE]":
            try:
                out.append(json.loads(line[6:]))
            except ValueError:
                continue
    return out


class AgentProtocolParts:
    def __init__(self) -> None:
        self._run_id, self._message_id = str(uuid.uuid4()), f"run-{uuid.uuid4().hex}"

    @staticmethod
    def _event(name: str, payload: object) -> bytes:
        return f"event: {name}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n".encode()

    def start(self) -> bytes:
        return self._event("metadata", {"run_id": self._run_id})

    def delta(self, text: str) -> bytes:
        return self._event("messages", [{"type": "AIMessageChunk", "content": text, "id": self._message_id}, {}])

    def step(self, item: dict[str, Any]) -> bytes:
        return self._event("custom", item)

    def done(self, completion: dict[str, Any], answer: str) -> bytes:
        return self._event("values", values(completion, answer))

    def error(self, error: dict[str, Any]) -> bytes:
        # LangGraph sunucusunun hata olayı: {"error": <kod>, "message": ...}; Hisar ayrıntısı (`details`) eklenir
        return self._event("error", {"error": error.get("code"), "message": error.get("message"),
                                     **({"details": error["details"]} if error.get("details") else {})})

    def end(self) -> bytes:
        return self._event("end", None)


class QuietParts(AgentProtocolParts):
    """Akışı kapalı asistanın iç akışı (CAK): portal ve gömülü pencere bağlantısı canlı kalır, sıra olayı görünür.
    Metin parçası ve adım yerine sabit yorum satırı gider (istemci atlar); cevap sonda, denetimden geçmiş hâliyle."""
    _SILENT = b": bekliyor\n\n"

    def delta(self, text: str) -> bytes:
        return self._SILENT

    def step(self, item: dict[str, Any]) -> bytes:
        return super().step(item) if item.get("type") == "queued" else self._SILENT


async def single_parts(completion: dict[str, Any]) -> AsyncIterator[bytes]:
    """Akış kapalıyken (platform ya da asistan) tek seferlik cevap Agent Protocol akışı olarak."""
    parts = AgentProtocolParts()
    yield parts.start()
    yield parts.done(completion, completion["choices"][0]["message"].get("content") or "")
    yield parts.end()


_ACCEPTED = frozenset({"assistant_id", "input", "context", "command", "stream_mode", "metadata"})
_OFF_BY_DEFAULT = frozenset({"stream_subgraphs", "stream_resumable"})


def chat_body(payload: object, *, stream: bool) -> dict[str, Any]:
    """Agent Protocol koşu isteği → koşucunun girdisi. `input.messages` iletiler, `context` koşu bağlamı
    (sözleşmede `RunContext`), onay kararı `command.resume = {action_id, decision}`. Durumsuz koşu: thread yok,
    geçmişi çağıran verir. Bilinmeyen Agent Protocol alanları (checkpoint, webhook...) desteklenmez → 422."""
    if not is_object(payload):
        raise AppError("validation_error", 422, "Gövde nesne olmalı")
    # İstemcinin varsayılan olarak gönderdiği kapalı bayraklar (stream_subgraphs, stream_resumable) kabul edilir
    unsupported = {k for k, v in payload.items() if k not in _ACCEPTED and (k not in _OFF_BY_DEFAULT or v)}
    if unsupported:
        raise AppError("validation_error", 422, f"Desteklenmeyen alan: {sorted(unsupported)[0]}")
    assistant = payload.get("assistant_id")
    if not isinstance(assistant, str) or not assistant.startswith(AGENT_ID_PREFIXES):
        raise AppError("assistant_not_found", 404, "Asistan bulunamadı")
    inp = inp if is_object(inp := payload.get("input")) else {}
    context = context if is_object(context := payload.get("context")) else {}
    metadata = dict(context)
    resume = command.get("resume") if is_object(command := payload.get("command")) else None
    if resume is not None:
        if not is_object(resume):
            raise AppError("validation_error", 422, "Karar: {action_id, decision}")
        metadata["hisar_action"] = {"id": resume.get("action_id"), "decision": resume.get("decision"),
                                    **{k: resume[k] for k in ("args", "message") if k in resume}}
    return {"model": assistant, "messages": inp.get("messages"), "metadata": metadata, "stream": stream}
