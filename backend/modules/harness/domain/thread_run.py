"""Thread'de koşu (H20 adım 8a, Agent Protocol; LangGraph Server API biçimi): istek gövdesi ve koşu nesnesi.

`input.messages` bu koşunun yeni iletileri (geçmiş thread'in checkpoint'inde); onayda duran thread `command.resume`
ile sürer (K12: `approve` | `reject` ya da `{decision}`). `multitask_strategy` (K8): `reject` (thread meşgulse 409)
ya da `enqueue` (sıraya). `webhook` kurumun kayıtlı ve etkin adreslerinden biri olmalı; `metadata.user_id` son
kullanıcı ölçümü (8d).
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Any

from hisar_core.errors import AppError
from modules.harness.domain.assistant import AGENT_ID_MAX, AGENT_ID_PREFIXES
from modules.harness.domain.decision import parse as parse_decision
from modules.harness.domain.decision import wire
from modules.harness.domain.json_shapes import is_array, is_object
from modules.harness.domain.run import CONTENT_MAX, MESSAGES_MAX, Run, end_user_of

STRATEGIES = ("reject", "enqueue")
WEBHOOK_URL_MAX = 2000      # koşu başına webhook adresi (biçimi webhook kuralı denetler)
_ACCEPTED = frozenset({"assistant_id", "input", "command", "metadata", "context", "stream_mode", "multitask_strategy",
                       "webhook"})
_OFF_BY_DEFAULT = frozenset({"stream_subgraphs", "stream_resumable"})
_ROLES = {"user": "user", "human": "user", "assistant": "assistant", "ai": "assistant"}
# Agent Protocol koşu durumu ← çalıştırma API'sinin adı (tablo Agent Protocol adlarıyla; pg_runs eşler)
AP_STATUS = {"queued": "pending", "running": "running", "requires_action": "interrupted", "cancelled": "interrupted",
             "completed": "success", "failed": "error"}


@dataclass(frozen=True)
class ThreadRunRequest:
    assistant: str                                       # assistant:<kısa ad>[@vN]
    messages: list[dict[str, Any]]                       # bu koşunun girdisi (devamda boş)
    decision: dict[str, Any] | None = None               # {decision, args?, message?} (karar türleri: decision.py)
    metadata: dict[str, Any] = field(default_factory=dict[str, Any])
    context: dict[str, Any] = field(default_factory=dict[str, Any])   # koşu bağlamı (collection_ids), stateless gibi
    strategy: str = "reject"
    end_user: str | None = None                          # metadata.user_id (son kullanıcı ölçümü, 8d)
    webhook: str | None = None                           # kurumun kayıtlı adreslerinden biri (8d)


def parse_thread_run(payload: object) -> ThreadRunRequest:
    if not is_object(payload):
        raise AppError("validation_error", 422, "Gövde nesne olmalı")
    unsupported = {k for k, v in payload.items() if k not in _ACCEPTED and (k not in _OFF_BY_DEFAULT or v)}
    if unsupported:
        raise AppError("validation_error", 422, f"Desteklenmeyen alan: {sorted(unsupported)[0]}")
    assistant = payload.get("assistant_id")
    if not isinstance(assistant, str) or not assistant.startswith(AGENT_ID_PREFIXES) or len(assistant) > AGENT_ID_MAX:
        raise AppError("assistant_not_found", 404, "Asistan bulunamadı")
    strategy = payload.get("multitask_strategy") or "reject"
    if strategy not in STRATEGIES:
        raise AppError("validation_error", 422, "multitask_strategy: reject | enqueue")
    metadata: object = payload.get("metadata") or {}
    context: object = payload.get("context") or {}
    if not is_object(metadata) or not is_object(context):
        raise AppError("validation_error", 422, "metadata ve context nesne olmalı")
    end_user = end_user_of(metadata.get("user_id"))
    webhook = payload.get("webhook")
    if webhook is not None and (not isinstance(webhook, str) or not 0 < len(webhook) <= WEBHOOK_URL_MAX):
        raise AppError("validation_error", 422, "webhook: adres")
    command = payload.get("command")
    decision = _decision(command) if command is not None else None
    raw = inp.get("messages") if is_object(inp := payload.get("input")) else None
    if decision is not None:
        if raw:
            raise AppError("validation_error", 422, "command.resume ile birlikte input verilmez")
        return ThreadRunRequest(assistant, [], decision, metadata, context, strategy, end_user, webhook)
    return ThreadRunRequest(assistant, _messages(raw), None, metadata, context, strategy, end_user, webhook)


def run_out(run: Run) -> dict[str, Any]:
    """Agent Protocol koşu nesnesi (langgraph_sdk `Run`)."""
    return {"run_id": str(run.id), "thread_id": str(run.thread_id) if run.thread_id else None,
            "assistant_id": run.model, "created_at": run.created_at.isoformat(),
            "updated_at": run.updated_at.isoformat(), "status": AP_STATUS[run.status],
            "metadata": run.input.get("metadata") or {},
            "multitask_strategy": run.input.get("multitask_strategy") or "reject", "kwargs": {}}


def _decision(command: object) -> dict[str, Any]:
    """`command.resume`: düz karar (`approve` | `reject`) ya da `{decision, args?, message?}` (OT O4: `edit`,
    `respond`). İşlem kimliği thread'in bekleyen işleminden gelir."""
    if not is_object(command) or set(command) - {"resume"}:
        raise AppError("validation_error", 422, "command: {resume: approve | reject | {decision, args?, message?}}")
    resume = command.get("resume")
    if isinstance(resume, str):
        resume = {"decision": resume}
    if not is_object(resume):
        raise AppError("validation_error", 422, "command: {resume: approve | reject | {decision, args?, message?}}")
    parsed = parse_decision(resume, action_id=uuid.UUID(int=0))    # biçim denetimi; kimlik devamda bekleyenden
    return {k: v for k, v in wire(parsed).items() if k != "id"}


def _messages(raw: object) -> list[dict[str, Any]]:
    if not is_array(raw) or not raw or len(raw) > MESSAGES_MAX:
        raise AppError("validation_error", 422, f"input.messages: 1–{MESSAGES_MAX} ileti")
    out: list[dict[str, Any]] = []
    for m in raw:
        role = _ROLES.get(str(m.get("role") or m.get("type"))) if is_object(m) else None
        content = m.get("content") if is_object(m) else None
        if role is None or not isinstance(content, str) or len(content) > CONTENT_MAX:
            raise AppError("validation_error", 422, "İleti: {role: user|assistant, content: dize}")
        out.append({"role": role, "content": content})
    if out[-1]["role"] != "user":
        raise AppError("validation_error", 422, "Son ileti kullanıcıdan gelmeli")
    return out
