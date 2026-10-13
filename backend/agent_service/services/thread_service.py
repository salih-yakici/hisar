"""Agent Protocol thread uçları (AP adım 2): LangGraph Server API biçimi, kaynak conversations `Threads` sözleşmesi.

Thread'in sahibi API anahtarıdır (anahtarın izi); portal sohbet ve gömme anahtarı 404 (portal konuşmaları portalın
kendi API'sinde). Durum ve geçmiş sahibin kendi iletilerinden; LangGraph'ın iç ara adımları dökülmez. Kopyalama,
budama, durumu elle yazma ve checkpoint'ten okuma yok (AP K4).
"""
from __future__ import annotations

from typing import Any
from uuid import UUID

from agent_service.domain.caller import CallerKey
from agent_service.domain.run import key_ref
from agent_service.ports import TenantLimits
from hisar_core.errors import AppError
from hisar_core.limits import Limit
from modules.conversations.contract import THREAD_SORTS, Thread, ThreadMessage, Threads, clean_metadata

THREAD_FIELDS = ("thread_id", "created_at", "updated_at", "metadata", "status", "values", "interrupts")
_CREATE_KEYS = {"thread_id", "metadata", "if_exists"}
_SEARCH_KEYS = {"metadata", "ids", "status", "limit", "offset", "sort_by", "sort_order", "select"}
_COUNT_KEYS = {"metadata", "status"}
_HISTORY_KEYS = {"limit", "before", "metadata"}


def _message(thread_id: UUID, m: ThreadMessage) -> dict:
    return {"type": "human" if m.role == "user" else "ai", "content": m.content, "id": f"{thread_id}:{m.seq}"}


def _checkpoint(thread_id: UUID, n: int) -> dict:
    """Checkpoint kimliği = durumdaki ileti sayısı (iç LangGraph checkpoint'i değil)."""
    return {"thread_id": str(thread_id), "checkpoint_ns": "", "checkpoint_id": str(n)}


def thread_out(t: Thread, messages: list[ThreadMessage] | None = None) -> dict:
    return {"thread_id": str(t.id), "created_at": t.created_at.isoformat() if t.created_at else None,
            "updated_at": t.updated_at.isoformat() if t.updated_at else None, "metadata": t.metadata,
            "status": "idle",
            "values": None if messages is None else {"messages": [_message(t.id, m) for m in messages]},
            "interrupts": {}}


def _state(t: Thread, messages: list[ThreadMessage], n: int) -> dict:
    """İlk `n` iletiden sonraki durum."""
    created = messages[n - 1].created_at if n and messages[n - 1].created_at else t.created_at
    return {"values": {"messages": [_message(t.id, m) for m in messages[:n]]}, "next": [],
            "checkpoint": _checkpoint(t.id, n), "metadata": {}, "created_at": created.isoformat() if created else None,
            "parent_checkpoint": _checkpoint(t.id, n - 1) if n else None, "tasks": [], "interrupts": []}


class ThreadService:
    def __init__(self, threads: Threads, limits: TenantLimits) -> None:
        self._threads, self._limits = threads, limits

    async def create(self, caller: CallerKey, payload: object) -> dict:
        owner, body = _owner(caller), _body(payload, _CREATE_KEYS)
        metadata = _metadata(body.get("metadata"))
        thread_id = _uuid(body.get("thread_id")) if body.get("thread_id") is not None else None
        if_exists = body.get("if_exists") or "raise"
        if if_exists not in ("raise", "do_nothing"):
            raise AppError("validation_error", 422, "if_exists: raise | do_nothing")
        if thread_id is not None and if_exists == "do_nothing":
            existing = await self._threads.get(caller.tenant_id, owner, thread_id)
            if existing is not None:
                return thread_out(existing)
        cap = await self._limits.get(caller.tenant_id, Limit.THREADS_PER_KEY)
        if await self._threads.count(caller.tenant_id, owner) >= cap:
            raise AppError("thread_limit_reached", 429, f"Anahtar başına en çok {cap} thread")
        return thread_out(await self._threads.create(caller.tenant_id, owner, metadata, thread_id))

    async def get(self, caller: CallerKey, thread_id: str) -> dict:
        t, messages = await self._load(caller, thread_id)
        return thread_out(t, messages)

    async def search(self, caller: CallerKey, payload: object) -> list[dict]:
        owner, body = _owner(caller), _body(payload, _SEARCH_KEYS)
        metadata, idle = _metadata(body.get("metadata")), _status(body.get("status"))
        limit, offset = await self._page(caller, body)
        sort, order = body.get("sort_by") or "updated_at", body.get("sort_order") or "desc"
        if sort not in THREAD_SORTS or order not in ("asc", "desc"):
            raise AppError("validation_error", 422, f"sort_by: {', '.join(THREAD_SORTS)}; sort_order: asc | desc")
        select = body.get("select")
        if select is not None and (not isinstance(select, list) or set(select) - set(THREAD_FIELDS)):
            raise AppError("validation_error", 422, "select: bilinmeyen alan")
        ids = body.get("ids")
        if ids is not None and not isinstance(ids, list):
            raise AppError("validation_error", 422, "ids liste olmalı")
        if not idle:
            return []
        found = await self._threads.search(caller.tenant_id, owner, metadata=metadata or None,
                                           ids=tuple(_uuid(i) for i in ids) if ids is not None else None,
                                           sort=sort, descending=order == "desc", limit=limit, offset=offset)
        return [{k: v for k, v in thread_out(t).items() if select is None or k in select} for t in found]

    async def count(self, caller: CallerKey, payload: object) -> int:
        owner, body = _owner(caller), _body(payload, _COUNT_KEYS)
        metadata, idle = _metadata(body.get("metadata")), _status(body.get("status"))
        return await self._threads.count(caller.tenant_id, owner, metadata or None) if idle else 0

    async def update(self, caller: CallerKey, thread_id: str, payload: object) -> dict:
        owner, body = _owner(caller), _body(payload, {"metadata"})
        updated = await self._threads.update_metadata(caller.tenant_id, owner, _uuid(thread_id),
                                                      _metadata(body.get("metadata")))
        if updated is None:
            raise _missing()
        return thread_out(updated)

    async def delete(self, caller: CallerKey, thread_id: str) -> None:
        if not await self._threads.delete(caller.tenant_id, _owner(caller), _uuid(thread_id)):
            raise _missing()

    async def state(self, caller: CallerKey, thread_id: str) -> dict:
        t, messages = await self._load(caller, thread_id)
        return _state(t, messages, len(messages))

    async def history(self, caller: CallerKey, thread_id: str, payload: object) -> list[dict]:
        """Her asistan cevabından sonraki durum, en yeni önce; `before` o checkpoint'ten öncekiler."""
        body = _body(payload, _HISTORY_KEYS)
        t, messages = await self._load(caller, thread_id)
        limit = body.get("limit", 10)
        page_max = await self._limits.get(caller.tenant_id, Limit.AGENT_PROTOCOL_PAGE_MAX)
        if not (_int(limit) and 1 <= limit <= page_max):
            raise AppError("validation_error", 422, f"limit 1–{page_max} olmalı")
        if body.get("metadata"):
            return []                                    # checkpoint'lerde metadata yok
        cut = len(messages)
        before = body.get("before")
        if before is not None:
            raw = before.get("configurable", before).get("checkpoint_id") if isinstance(before, dict) else before
            if not (isinstance(raw, str) and raw.isdigit()):
                raise AppError("validation_error", 422, "before: checkpoint_id")
            cut = int(raw) - 1
        points = [n for n in range(min(cut, len(messages)), 0, -1) if messages[n - 1].role == "assistant"]
        return [_state(t, messages, n) for n in points[:limit]]

    async def _load(self, caller: CallerKey, thread_id: str) -> tuple[Thread, list[ThreadMessage]]:
        owner, tid = _owner(caller), _uuid(thread_id)
        t = await self._threads.get(caller.tenant_id, owner, tid)
        messages = await self._threads.messages(caller.tenant_id, owner, tid) if t is not None else None
        if t is None or messages is None:
            raise _missing()
        return t, messages

    async def _page(self, caller: CallerKey, body: dict) -> tuple[int, int]:
        page_max = await self._limits.get(caller.tenant_id, Limit.AGENT_PROTOCOL_PAGE_MAX)
        limit, offset = body.get("limit", 10), body.get("offset", 0)
        if not (_int(limit) and 1 <= limit <= page_max and _int(offset) and offset >= 0):
            raise AppError("validation_error", 422, f"limit 1–{page_max}, offset ≥ 0 olmalı")
        return limit, offset


def _owner(caller: CallerKey) -> str:
    """Thread'in sahibi API anahtarı; portal sohbet ve gömme anahtarında thread yok (404)."""
    if caller.is_portal_chat or caller.is_embed:
        raise AppError("not_found", 404, "Bulunamadı")
    return key_ref(caller.key)


def _body(payload: object, allowed: set[str]) -> dict[str, Any]:
    if payload is None:
        return {}
    if not isinstance(payload, dict):
        raise AppError("validation_error", 422, "Gövde nesne olmalı")
    unknown = set(payload) - allowed
    if unknown:
        raise AppError("validation_error", 422, f"Desteklenmeyen alan: {sorted(unknown)[0]}")
    return payload


def _metadata(raw: object) -> dict:
    try:
        return clean_metadata(raw)
    except ValueError as exc:
        raise AppError("validation_error", 422, str(exc)) from None


def _status(raw: object) -> bool:
    """Durum süzgeci: thread'ler bugün hep `idle` (onay bekleyen işlem adım 3'te `interrupted`)."""
    if raw is not None and raw not in ("idle", "busy", "interrupted", "error"):
        raise AppError("validation_error", 422, "status: idle | busy | interrupted | error")
    return raw in (None, "idle")


def _uuid(raw: object) -> UUID:
    try:
        return UUID(str(raw))
    except ValueError:
        raise _missing() from None


def _int(v: object) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _missing() -> AppError:
    return AppError("not_found", 404, "Thread bulunamadı")
