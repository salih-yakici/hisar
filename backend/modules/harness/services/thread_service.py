"""Agent Protocol thread uçları (AP adım 2; H20 adım 8a): LangGraph Server API biçimi.

Thread'in kimliği, sahibi ve meta verisi conversations `Threads` sözleşmesinde; durumu ve geçmişi harness'in
checkpointer'ında (LangGraph thread'i aynı kimlikle), durumu (idle / busy / interrupted / error) koşulardan. Sahibi API
anahtarıdır (anahtarın izi); portal sohbet ve gömme anahtarı 404 (portal konuşmaları portalın kendi API'sinde).
İletiler LangGraph biçiminde (K11: human, ai + tool_calls, tool); koşunun iç payı (`artifact`) ve kullanım meta verisi
dökülmez. Kopyalama, budama ve durumu elle yazma yok (AP K4).
"""
from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.json_values import as_object, is_array, is_object
from hisar_core.limits import Limit
from modules.conversations.contract import THREAD_SORTS, Thread, Threads, clean_metadata
from modules.harness.domain import run_trail
from modules.harness.domain.caller import CallerKey
from modules.harness.domain.run import key_ref
from modules.harness.domain.run_trail import RUN_KEY, SEALED_KEY
from modules.harness.ports import RunStore, TenantLimits
from modules.harness.services.answer_checks import EXECUTED_WRITE

Checkpoints = Callable[[UUID], Awaitable[Any]]       # kiracı → LangGraph checkpointer (ADR-064)
STATUSES = ("idle", "busy", "interrupted", "error")
_HIDDEN = {"artifact", "usage_metadata", "response_metadata"}

THREAD_FIELDS = ("thread_id", "created_at", "updated_at", "metadata", "status", "values", "interrupts")
_CREATE_KEYS = {"thread_id", "metadata", "if_exists"}
_SEARCH_KEYS = {"metadata", "ids", "status", "limit", "offset", "sort_by", "sort_order", "select"}
_COUNT_KEYS = {"metadata", "status"}
_HISTORY_KEYS = {"limit", "before", "metadata"}


def message_out(m: Any) -> dict[str, Any]:
    """LangChain iletisi → LangGraph sunucusunun dökümü (K11); iç pay, kullanım ve iç yürütülmüş yazma işareti (YI
    K7) çıkar; alan listesi değişmez."""
    out: dict[str, Any] = m.model_dump(exclude=_HIDDEN) if hasattr(m, "model_dump") else dict(m)
    kwargs = out.get("additional_kwargs")
    if is_object(kwargs) and EXECUTED_WRITE in kwargs:
        out["additional_kwargs"] = {k: v for k, v in kwargs.items() if k != EXECUTED_WRITE}
    return out


def thread_out(t: Thread, status: str = "idle", values: dict[str, Any] | None = None,
               interrupts: list[Any] | None = None) -> dict[str, Any]:
    return {"thread_id": str(t.id), "created_at": t.created_at.isoformat() if t.created_at else None,
            "updated_at": t.updated_at.isoformat() if t.updated_at else None, "metadata": t.metadata,
            "status": status, "values": values, "interrupts": {"": interrupts} if interrupts else {}}


def _checkpoint(thread_id: UUID, config: dict[str, Any] | None) -> dict[str, Any] | None:
    if not config:
        return None
    return {"thread_id": str(thread_id), "checkpoint_ns": config["configurable"].get("checkpoint_ns", ""),
            "checkpoint_id": config["configurable"].get("checkpoint_id")}


def _interrupts(tup: Any, required: dict[str, Any] | None) -> list[dict[str, Any]]:
    """Bekleyen kesintiler; değer koşunun bekleyen işlemiyle (araç, argüman) zenginleşir (K12)."""
    out: list[dict[str, Any]] = []
    action: dict[str, Any] = (required or {}).get("action") or {}
    for _task, channel, value in tup.pending_writes or ():
        if channel == "__interrupt__":
            pending: list[Any] = value if is_array(value) else [value]      # LangGraph `Interrupt` nesneleri
            for i in pending:
                v = i.value if is_object(i.value) else {"value": i.value}
                out.append({"value": v | action, "id": i.id})
    return out


def _conversation_only(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Mühürlü ajanın thread'i (MP D3): kullanıcı iletileri ve ajanın metin cevapları; araç çağrısı ve araç sonucu
    (skill metni, kod çıktısı, bağlı sistem yanıtı) dışarı verilmez, checkpoint'te kalır."""
    out: list[dict[str, Any]] = []
    for m in messages:
        if m.get("type") == "human":
            out.append(m)
        elif m.get("type") == "ai":
            content = m.get("content")
            text = content if isinstance(content, str) else "".join(
                str(b.get("text", "")) for b in content or () if is_object(b) and b.get("type") == "text")
            if text.strip():
                out.append({**m, "content": text, "tool_calls": [], "invalid_tool_calls": [],
                            "additional_kwargs": {}})
    return out


def state_out(thread_id: UUID, tup: Any, required: dict[str, Any] | None = None) -> dict[str, Any]:
    """Checkpoint → Agent Protocol thread durumu."""
    if tup is None:
        return {"values": {"messages": []}, "next": [], "checkpoint": _checkpoint(thread_id, {"configurable": {}}),
                "metadata": {}, "created_at": None, "parent_checkpoint": None, "tasks": [], "interrupts": []}
    interrupts = _interrupts(tup, required)
    meta: dict[str, Any] = tup.metadata or {}
    messages = [message_out(m) for m in tup.checkpoint["channel_values"].get("messages", [])]
    if meta.get(SEALED_KEY):
        messages = _conversation_only(messages)
    return {"values": {"messages": messages},
            "next": ["tools"] if interrupts else [], "checkpoint": _checkpoint(thread_id, tup.config),
            "metadata": {"source": meta.get("source"), "step": meta.get("step"), "run_id": meta.get(RUN_KEY)},
            "created_at": tup.checkpoint.get("ts"), "parent_checkpoint": _checkpoint(thread_id, tup.parent_config),
            "tasks": [], "interrupts": interrupts}


class ThreadService:
    def __init__(self, threads: Threads, limits: TenantLimits, runs: RunStore, checkpoints: Checkpoints) -> None:
        self._threads, self._limits, self._runs, self._checkpoints = threads, limits, runs, checkpoints

    async def create(self, caller: CallerKey, payload: object) -> dict[str, Any]:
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

    async def get(self, caller: CallerKey, thread_id: str) -> dict[str, Any]:
        t = await self.owned(caller, thread_id)
        status = (await self._runs.thread_activity(caller.tenant_id, [t.id])).get(t.id, "idle")
        state = await self._state(caller, t.id)
        return thread_out(t, status, state["values"], state["interrupts"])

    async def search(self, caller: CallerKey, payload: object) -> list[dict[str, Any]]:
        owner, body = _owner(caller), _body(payload, _SEARCH_KEYS)
        metadata, status = _metadata(body.get("metadata")), _status(body.get("status"))
        limit, offset = await self._page(caller, body)
        sort, order = body.get("sort_by") or "updated_at", body.get("sort_order") or "desc"
        if sort not in THREAD_SORTS or order not in ("asc", "desc"):
            raise AppError("validation_error", 422, f"sort_by: {', '.join(THREAD_SORTS)}; sort_order: asc | desc")
        select = body.get("select")
        if select is not None and (not is_array(select) or set(select) - set(THREAD_FIELDS)):
            raise AppError("validation_error", 422, "select: bilinmeyen alan")
        ids = body.get("ids")
        if ids is not None and not is_array(ids):
            raise AppError("validation_error", 422, "ids liste olmalı")
        activity = await self._runs.thread_activity(caller.tenant_id)
        only, exclude = _by_status(activity, status, tuple(_uuid(i) for i in ids) if ids is not None else None)
        found = await self._threads.search(caller.tenant_id, owner, metadata=metadata or None, ids=only,
                                           exclude=exclude, sort=sort, descending=order == "desc", limit=limit,
                                           offset=offset)
        return [{k: v for k, v in thread_out(t, activity.get(t.id, "idle")).items() if select is None or k in select}
                for t in found]

    async def count(self, caller: CallerKey, payload: object) -> int:
        owner, body = _owner(caller), _body(payload, _COUNT_KEYS)
        metadata, status = _metadata(body.get("metadata")), _status(body.get("status"))
        only, exclude = _by_status(await self._runs.thread_activity(caller.tenant_id), status, None)
        return await self._threads.count(caller.tenant_id, owner, metadata or None, ids=only, exclude=exclude)

    async def update(self, caller: CallerKey, thread_id: str, payload: object) -> dict[str, Any]:
        owner, body = _owner(caller), _body(payload, {"metadata"})
        updated = await self._threads.update_metadata(caller.tenant_id, owner, _uuid(thread_id),
                                                      _metadata(body.get("metadata")))
        if updated is None:
            raise _missing()
        return thread_out(updated, (await self._runs.thread_activity(caller.tenant_id, [updated.id])).get(
            updated.id, "idle"))

    async def delete(self, caller: CallerKey, thread_id: str) -> None:
        if not await self._threads.delete(caller.tenant_id, _owner(caller), _uuid(thread_id)):
            raise _missing()

    async def state(self, caller: CallerKey, thread_id: str) -> dict[str, Any]:
        t = await self.owned(caller, thread_id)
        return await self._state(caller, t.id)

    async def history(self, caller: CallerKey, thread_id: str, payload: object) -> list[dict[str, Any]]:
        """Checkpoint'ler, en yeni önce (`aget_state_history` gibi); `before` o checkpoint'ten öncekiler,
        `metadata` checkpoint meta verisinde içerme."""
        body = _body(payload, _HISTORY_KEYS)
        t = await self.owned(caller, thread_id)
        limit = body.get("limit", 10)
        page_max = await self._limits.get(caller.tenant_id, Limit.AGENT_PROTOCOL_PAGE_MAX)
        if not (_int(limit) and 1 <= limit <= page_max):
            raise AppError("validation_error", 422, f"limit 1–{page_max} olmalı")
        before = body.get("before")
        if before is not None:
            raw = as_object(before.get("configurable", before)).get("checkpoint_id") if is_object(before) else before
            if not isinstance(raw, str) or not raw:
                raise AppError("validation_error", 422, "before: checkpoint_id")
            before = {"configurable": {"thread_id": str(t.id), "checkpoint_ns": "", "checkpoint_id": raw}}
        metadata = body.get("metadata")
        if metadata is not None and not is_object(metadata):
            raise AppError("validation_error", 422, "metadata nesne olmalı")
        saver = await self._checkpoints(caller.tenant_id)
        return [state_out(t.id, tup) async for tup in saver.alist(
            {"configurable": {"thread_id": str(t.id), "checkpoint_ns": ""}}, filter=metadata or None, before=before,
            limit=limit)]

    async def run_steps(self, caller: CallerKey, thread_id: UUID, run_id: UUID) -> list[tuple[str, dict[str, Any]]]:
        """Koşunun checkpoint'e girmiş adımları (araç iletilerinin `artifact` payı): (ileti kimliği, adım olayı).
        Yeniden bağlanan akış (K7a) bunlardan yeni olanları verir; metin parçası saklanmaz."""
        saver = await self._checkpoints(caller.tenant_id)
        tup = await saver.aget_tuple({"configurable": {"thread_id": str(thread_id), "checkpoint_ns": ""}})
        out: list[tuple[str, dict[str, Any]]] = []
        messages: list[Any] = tup.checkpoint["channel_values"].get("messages", []) if tup else []
        for m in messages:
            if getattr(m, "type", None) == "tool":
                steps, _, _ = run_trail.unpack(m.artifact, str(run_id))
                out += [(f"{m.id}:{i}", run_trail.step_event(s)) for i, s in enumerate(steps)]
        return out

    async def touch(self, caller: CallerKey, thread: Thread) -> None:
        """Thread'de koşu: son etkinlik güncellenir (konuşma saklaması buradan sayar)."""
        await self._threads.touch(caller.tenant_id, _owner(caller), thread.id)

    async def owned(self, caller: CallerKey, thread_id: str | UUID) -> Thread:
        """Çağıranın thread'i; değilse 404."""
        t = await self._threads.get(caller.tenant_id, _owner(caller), _uuid(thread_id))
        if t is None:
            raise _missing()
        return t

    async def _state(self, caller: CallerKey, thread_id: UUID) -> dict[str, Any]:
        saver = await self._checkpoints(caller.tenant_id)
        tup = await saver.aget_tuple({"configurable": {"thread_id": str(thread_id), "checkpoint_ns": ""}})
        last = await self._runs.last_thread_run(caller.tenant_id, thread_id) if tup and tup.pending_writes else None
        return state_out(thread_id, tup, last.required_action if last else None)

    async def _page(self, caller: CallerKey, body: dict[str, Any]) -> tuple[int, int]:
        page_max = await self._limits.get(caller.tenant_id, Limit.AGENT_PROTOCOL_PAGE_MAX)
        limit, offset = body.get("limit", 10), body.get("offset", 0)
        if not (_int(limit) and 1 <= limit <= page_max and _int(offset) and offset >= 0):
            raise AppError("validation_error", 422, f"limit 1–{page_max}, offset ≥ 0 olmalı")
        return limit, offset


def _owner(caller: CallerKey) -> str:
    """Thread'in sahibi API anahtarı; portal sohbet, gömme ve telefon anahtarında thread yok (404)."""
    if caller.is_portal_chat or caller.is_embed or caller.is_phone:
        raise AppError("not_found", 404, "Bulunamadı")
    return key_ref(caller.key)


def _body(payload: object, allowed: set[str]) -> dict[str, Any]:
    if payload is None:
        return {}
    if not is_object(payload):
        raise AppError("validation_error", 422, "Gövde nesne olmalı")
    unknown = set(payload) - allowed
    if unknown:
        raise AppError("validation_error", 422, f"Desteklenmeyen alan: {sorted(unknown)[0]}")
    return payload


def _metadata(raw: object) -> dict[str, Any]:
    try:
        return clean_metadata(raw)
    except ValueError as exc:
        raise AppError("validation_error", 422, str(exc)) from None


def _status(raw: object) -> str | None:
    if raw is not None and raw not in STATUSES:
        raise AppError("validation_error", 422, "status: idle | busy | interrupted | error")
    return raw


def _by_status(activity: dict[UUID, str], status: str | None,
               ids: tuple[UUID, ...] | None) -> tuple[tuple[UUID, ...] | None, tuple[UUID, ...]]:
    """Durum süzgeci → (yalnızca bunlar, bunlar hariç). Durum koşulardan (harness); boşta = koşusu olmayan da."""
    if status is None:
        return ids, ()
    if status == "idle":
        return ids, tuple(activity)
    matching = tuple(i for i, a in activity.items() if a == status and (ids is None or i in ids))
    return matching, ()


def _uuid(raw: object) -> UUID:
    try:
        return UUID(str(raw))
    except ValueError:
        raise _missing() from None


def _int(v: object) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _missing() -> AppError:
    return AppError("not_found", 404, "Thread bulunamadı")
