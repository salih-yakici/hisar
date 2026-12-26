"""Çalıştırma API'si (ADR-046): durumlar, girdi doğrulama ve sohbet yanıtından çalıştırma çıktısına dönüşüm (saf).

OpenAI Responses kavramlarıyla hizalı: bir çalıştırma ya biter (`completed`), ya onay bekler (`requires_action`),
ya da hata / iptal ile kapanır. Onaya düşen çalıştırma aynı kimlikle `actions` ucundan sürer (ADR-044 checkpointer).
"""
from __future__ import annotations

import base64
import binascii
import hashlib
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.json_values import is_array, is_object
from modules.harness.contract import AgentRunStatus
from modules.harness.domain.assistant import AGENT_ID_MAX, AGENT_ID_PREFIXES

STATUSES = tuple(AgentRunStatus)
ACTIVE = frozenset({AgentRunStatus.QUEUED, AgentRunStatus.RUNNING})
MESSAGES_MAX = 50
CONTENT_MAX = 100_000


END_USER = re.compile(r"[A-Za-z0-9._:-]{1,64}")


def end_user_of(raw: object) -> str | None:
    """Son kullanıcı (H20 adım 8d): Agent Protocol `metadata.user_id` / OpenAI `user`. Kimliktir, içerik değil;
    biçim dışıysa 422 (sessizce düşmez: ölçüm yanlış olurdu)."""
    if raw is None:
        return None
    if not isinstance(raw, str) or not END_USER.fullmatch(raw):
        raise AppError("validation_error", 422, "user: [A-Za-z0-9._:-]{1,64}")
    return raw


def end_user_if_valid(raw: object) -> str | None:
    """Koşucu girişi: /v1/chat/completions'ta OpenAI `user` serbest metindir; biçim dışıysa ölçülmez (istemci
    bozulmaz). /v1/runs ve thread koşusu girişte `end_user_of` ile denetler."""
    return raw if isinstance(raw, str) and END_USER.fullmatch(raw) else None


def key_ref(key: str) -> str:
    """Anahtarın kalıcı izi (anahtar saklanmaz): çalıştırmayı yalnızca başlatan anahtar görür ve karar verir."""
    return hashlib.sha256(key.encode()).hexdigest()[:24]


@dataclass(frozen=True)
class Run:
    id: UUID
    tenant_id: UUID
    key_ref: str
    key_alias: str | None
    model: str
    status: AgentRunStatus
    input: dict[str, Any]
    output: dict[str, Any] | None
    required_action: dict[str, Any] | None
    error_code: str | None
    created_at: datetime
    updated_at: datetime
    durable: bool = False              # arka plan (DBOS, H20 adım 7b): işçi yürütür, düşerse kurtarılır
    thread_id: UUID | None = None      # Agent Protocol thread'i (H20 adım 8a); /v1/runs koşusunda yok
    task_id: UUID | None = None        # otonom görevin koşusu (OT O1); dış görünümde yok


@dataclass(frozen=True)
class Claimed:
    """İşçinin aldığı kuyruk koşusu (göç 0056): şifreli anahtar, satır içi dosyalar (base64), devam kararı.
    `recovered`: koşu zaten running'di — DBOS düşen işi yeniden yürütüyor; grafik checkpointer'dan sürer."""
    run: Run
    key_sealed: str
    files: dict[str, str]
    command: dict[str, Any] | None
    recovered: bool


@dataclass(frozen=True)
class Reservation:
    """Koşuyla aynı işlemde ayrılan `Idempotency-Key` (CY2): kapsam, anahtar, gövdenin özeti."""
    scope: str
    key: str
    request_hash: str


@dataclass(frozen=True)
class RunRequest:
    model: str
    messages: list[dict[str, Any]]
    collection_ids: list[str] | None
    files: dict[str, bytes]
    stream: bool
    background: bool
    max_tokens: int | None
    end_user: str | None = None


def parse_request(body: object, files_max: int, file_max_bytes: int) -> RunRequest:
    """`POST /v1/runs` gövdesi. `input`: dize (tek kullanıcı iletisi) ya da [{role, content}]."""
    if not is_object(body):
        raise AppError("validation_error", 422, "Gövde JSON nesnesi olmalı")
    model = str(body.get("model") or "")
    if not model.startswith(AGENT_ID_PREFIXES) or len(model) > AGENT_ID_MAX:
        raise AppError("validation_error", 422, "model: assistant:<kısa ad>[@vN] ya da agent:<kurulum>")
    messages = _messages(body.get("input"))
    meta = meta if is_object(meta := body.get("metadata")) else {}
    collections = collections if is_array(collections := meta.get("collection_ids")) else None
    files = _files(body.get("attachments") or [], files_max, file_max_bytes)
    max_tokens = body.get("max_tokens")
    return RunRequest(model, messages, [str(c) for c in collections] if collections else None, files,
                      body.get("stream") is True, body.get("background") is True,
                      max_tokens if isinstance(max_tokens, int) and not isinstance(max_tokens, bool) else None,
                      end_user_of(body.get("user")))


def _messages(raw: object) -> list[dict[str, Any]]:
    if isinstance(raw, str):
        raw = [{"role": "user", "content": raw}]
    if not is_array(raw) or not raw or len(raw) > MESSAGES_MAX:
        raise AppError("validation_error", 422, f"input: dize ya da 1–{MESSAGES_MAX} ileti")
    messages: list[dict[str, Any]] = []
    for m in raw:
        role, content = (m.get("role"), m.get("content")) if is_object(m) else (None, None)
        if role not in ("user", "assistant") or not isinstance(content, str):
            raise AppError("validation_error", 422, "input iletisi: {role: user|assistant, content: dize}")
        if len(content) > CONTENT_MAX:
            raise AppError("validation_error", 422, f"İleti en çok {CONTENT_MAX} karakter")
        messages.append({"role": role, "content": content})
    if messages[-1]["role"] != "user":
        raise AppError("validation_error", 422, "Son ileti kullanıcıdan gelmeli")
    return messages


def _files(attachments: object, files_max: int, file_max_bytes: int) -> dict[str, bytes]:
    files: dict[str, bytes] = {}
    if not is_array(attachments) or len(attachments) > files_max:
        raise AppError("validation_error", 422, f"En çok {files_max} dosya")
    for a in attachments:
        name, content = (a.get("name"), a.get("content_b64")) if is_object(a) else (None, None)
        if not isinstance(name, str) or not isinstance(content, str):
            raise AppError("validation_error", 422, "Dosya: {name, content_b64}")
        try:
            data = base64.b64decode(content, validate=True)
        except (binascii.Error, ValueError):
            raise AppError("validation_error", 422, "content_b64 geçerli base64 olmalı") from None
        if len(data) > file_max_bytes:
            raise AppError("payload_too_large", 413, f"Dosya en çok {file_max_bytes} bayt")
        files[name[:120]] = data
    return files


def outcome_of(completion_metadata: dict[str, Any],
               answer: str) -> tuple[str, dict[str, Any], dict[str, Any] | None]:
    """Sohbet yanıtının metadata'sı → (durum, çıktı, bekleyen işlem)."""
    pending = completion_metadata.get("pending_action")
    output: dict[str, Any] = {"text": answer, "sources": completion_metadata.get("sources") or [],
              "steps": completion_metadata.get("steps") or [], "files": completion_metadata.get("files") or [],
              **({"action": completion_metadata["action"]} if completion_metadata.get("action") else {})}
    if is_object(pending):
        return "requires_action", output, {"type": "approve_tool_call", "action": pending}
    return "completed", output, None


def failed_output(steps: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Hatayla biten koşunun çıktısı: yalnız o ana kadarki adımlar — yapılmış yazma görünür (CY2). Metin yazılmaz
    (engellenmiş cevap olabilir); adım yoksa çıktı da yok."""
    return outcome_of({"steps": steps}, "")[1] if steps else None


def run_chat_body(run: Run, command: dict[str, Any] | None = None) -> dict[str, Any]:
    """Ajan döngüsünün gövdesi koşunun girdisinden; devamda karar `hisar_action`."""
    body: dict[str, Any] = {"model": run.model, "messages": run.input["messages"], "metadata": {}}
    if run.input.get("collection_ids"):
        body["metadata"]["collection_ids"] = run.input["collection_ids"]
    if run.input.get("max_tokens"):
        body["max_tokens"] = run.input["max_tokens"]
    if run.input.get("user"):                           # son kullanıcı (8d)
        body["user"] = run.input["user"]
    if command is not None:
        body["metadata"]["hisar_action"] = command["action"]
    return body


def public(run: Run) -> dict[str, Any]:
    """Dış görünüm (anahtar izi dönmez)."""
    return {"id": str(run.id), "object": "run", "model": run.model, "status": run.status,
            "created_at": int(run.created_at.timestamp()), "output": run.output,
            "required_action": run.required_action,
            "error": {"code": run.error_code} if run.error_code else None}
