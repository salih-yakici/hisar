"""LangGraph checkpointer'ının Postgres uygulaması (göç 0035, ADR-044): onay bekleyen çalıştırmanın durumu.

`langgraph-checkpoint-postgres` yerine kendi saver'ımız: o paket psycopg ister ve RLS'siz tablolar açar (ANAYASA §7.2,
ADR-010). Bu saver kiracıya bağlıdır (bir çalıştırma = bir kiracı): her sorgu `tenant_session` (RLS) + açık
`tenant_id` (ANAYASA §7.1). Sözleşme LangGraph'ın `InMemorySaver`'ıyla aynı: checkpoint (kanal değerleri hariç),
sürümlü kanal blob'ları, görev yazımları. Yalnızca async yöntemler (harness `ainvoke` / `astream` kullanır).
İçerik (konuşma, araç çıktısı) loglanmaz; tablolar hisar_ro'ya kapalı (ANAYASA §7.7).
"""
from __future__ import annotations

from collections.abc import AsyncIterator, Sequence
from typing import Any
from uuid import UUID

from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import (
    WRITES_IDX_MAP,
    BaseCheckpointSaver,
    ChannelVersions,
    Checkpoint,
    CheckpointMetadata,
    CheckpointTuple,
    get_checkpoint_id,
    get_checkpoint_metadata,
)
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core.db import tenant_session

_COLS = "checkpoint_id, parent_id, type, checkpoint, metadata_type, metadata"


class PgCheckpointSaver(BaseCheckpointSaver):
    def __init__(self, sessions: async_sessionmaker[AsyncSession], tenant_id: UUID) -> None:
        super().__init__()
        self._sessions, self._t = sessions, tenant_id

    # --- yazma ------------------------------------------------------------------------------------------
    async def aput(self, config: RunnableConfig, checkpoint: Checkpoint, metadata: CheckpointMetadata,
                   new_versions: ChannelVersions) -> RunnableConfig:
        c = dict(checkpoint)
        thread_id, ns = _thread(config)
        values: dict[str, Any] = c.pop("channel_values", {})
        type_, payload = self.serde.dumps_typed(c)
        meta_type, meta = self.serde.dumps_typed(get_checkpoint_metadata(config, metadata))
        async with tenant_session(self._sessions, self._t) as s:
            for channel, version in new_versions.items():
                btype, blob = self.serde.dumps_typed(values[channel]) if channel in values else ("empty", b"")
                await s.execute(text("""
                    INSERT INTO agent_checkpoint_blobs (tenant_id, thread_id, checkpoint_ns, channel, version, type,
                                                        blob)
                    VALUES (:t, :th, :ns, :ch, :v, :ty, :b) ON CONFLICT DO NOTHING"""),
                    {"t": self._t, "th": thread_id, "ns": ns, "ch": channel, "v": str(version), "ty": btype, "b": blob})
            await s.execute(text("""
                INSERT INTO agent_checkpoints (tenant_id, thread_id, checkpoint_ns, checkpoint_id, parent_id, type,
                                               checkpoint, metadata_type, metadata)
                VALUES (:t, :th, :ns, :id, :p, :ty, :c, :mt, :m)
                ON CONFLICT (tenant_id, thread_id, checkpoint_ns, checkpoint_id)
                DO UPDATE SET checkpoint = EXCLUDED.checkpoint, metadata_type = EXCLUDED.metadata_type,
                              metadata = EXCLUDED.metadata"""),
                {"t": self._t, "th": thread_id, "ns": ns, "id": checkpoint["id"],
                 "p": config["configurable"].get("checkpoint_id"), "ty": type_, "c": payload, "mt": meta_type,
                 "m": meta})
        return {"configurable": {"thread_id": thread_id, "checkpoint_ns": ns, "checkpoint_id": checkpoint["id"]}}

    async def aput_writes(self, config: RunnableConfig, writes: Sequence[tuple[str, Any]], task_id: str,
                          task_path: str = "") -> None:
        thread_id, ns = _thread(config)
        checkpoint_id = config["configurable"]["checkpoint_id"]
        async with tenant_session(self._sessions, self._t) as s:
            for idx, (channel, value) in enumerate(writes):
                slot = WRITES_IDX_MAP.get(channel, idx)
                type_, blob = self.serde.dumps_typed(value)
                # Özel kanallar (hata, kesinti) aynı yuvayı günceller; sıradan yazımlar ilk yazılanla kalır
                conflict = "DO UPDATE SET channel = EXCLUDED.channel, type = EXCLUDED.type, value = EXCLUDED.value" \
                    if slot < 0 else "DO NOTHING"
                await s.execute(text(f"""
                    INSERT INTO agent_checkpoint_writes (tenant_id, thread_id, checkpoint_ns, checkpoint_id, task_id,
                                                         idx, channel, type, value, task_path)
                    VALUES (:t, :th, :ns, :cid, :task, :idx, :ch, :ty, :v, :path)
                    ON CONFLICT (tenant_id, thread_id, checkpoint_ns, checkpoint_id, task_id, idx) {conflict}"""),
                    {"t": self._t, "th": thread_id, "ns": ns, "cid": checkpoint_id, "task": task_id, "idx": slot,
                     "ch": channel, "ty": type_, "v": blob, "path": task_path})

    async def adelete_thread(self, thread_id: str) -> None:
        async with tenant_session(self._sessions, self._t) as s:
            for table in ("agent_checkpoint_writes", "agent_checkpoint_blobs", "agent_checkpoints"):
                await s.execute(text(f"DELETE FROM {table} WHERE tenant_id = :t AND thread_id = :th"),
                                {"t": self._t, "th": thread_id})

    # --- okuma ------------------------------------------------------------------------------------------
    async def aget_tuple(self, config: RunnableConfig) -> CheckpointTuple | None:
        thread_id, ns = _thread(config)
        checkpoint_id = get_checkpoint_id(config)
        async with tenant_session(self._sessions, self._t) as s:
            if checkpoint_id:
                row = (await s.execute(text(f"""
                    SELECT {_COLS} FROM agent_checkpoints
                     WHERE tenant_id = :t AND thread_id = :th AND checkpoint_ns = :ns AND checkpoint_id = :id"""),
                    {"t": self._t, "th": thread_id, "ns": ns, "id": checkpoint_id})).first()
            else:
                row = (await s.execute(text(f"""
                    SELECT {_COLS} FROM agent_checkpoints
                     WHERE tenant_id = :t AND thread_id = :th AND checkpoint_ns = :ns
                     ORDER BY checkpoint_id DESC LIMIT 1"""), {"t": self._t, "th": thread_id, "ns": ns})).first()
            if row is None:
                return None
            return await self._tuple(s, thread_id, ns, row)

    async def alist(self, config: RunnableConfig | None, *, filter: dict[str, Any] | None = None,
                    before: RunnableConfig | None = None, limit: int | None = None) -> AsyncIterator[CheckpointTuple]:
        if config is None:          # kiracılar arası tarama yok
            return
        thread_id, ns = _thread(config)
        clauses = ["tenant_id = :t", "thread_id = :th", "checkpoint_ns = :ns"]
        params: dict[str, Any] = {"t": self._t, "th": thread_id, "ns": ns}
        if before is not None and (before_id := get_checkpoint_id(before)):
            clauses.append("checkpoint_id < :before")
            params["before"] = before_id
        sql = f"SELECT {_COLS} FROM agent_checkpoints WHERE {' AND '.join(clauses)} ORDER BY checkpoint_id DESC"
        if limit:
            sql += f" LIMIT {int(limit)}"
        async with tenant_session(self._sessions, self._t) as s:
            rows = (await s.execute(text(sql), params)).all()
            tuples = [await self._tuple(s, thread_id, ns, r) for r in rows]
        for item in tuples:
            if filter and not all(item.metadata.get(k) == v for k, v in filter.items()):
                continue
            yield item

    async def _tuple(self, s: AsyncSession, thread_id: str, ns: str, row: Any) -> CheckpointTuple:
        checkpoint: dict = self.serde.loads_typed((row.type, bytes(row.checkpoint)))
        versions = checkpoint.get("channel_versions") or {}
        values: dict[str, Any] = {}
        if versions:
            blobs = await s.execute(text("""
                SELECT channel, version, type, blob FROM agent_checkpoint_blobs
                 WHERE tenant_id = :t AND thread_id = :th AND checkpoint_ns = :ns AND channel = ANY(:chs)"""),
                {"t": self._t, "th": thread_id, "ns": ns, "chs": list(versions)})
            for b in blobs:
                if str(versions.get(b.channel)) == b.version and b.type != "empty":
                    values[b.channel] = self.serde.loads_typed((b.type, bytes(b.blob)))
        writes = await s.execute(text("""
            SELECT task_id, channel, type, value FROM agent_checkpoint_writes
             WHERE tenant_id = :t AND thread_id = :th AND checkpoint_ns = :ns AND checkpoint_id = :id
             ORDER BY task_id, idx"""), {"t": self._t, "th": thread_id, "ns": ns, "id": row.checkpoint_id})
        metadata = self.serde.loads_typed((row.metadata_type, bytes(row.metadata))) if row.metadata else {}
        return CheckpointTuple(
            config={"configurable": {"thread_id": thread_id, "checkpoint_ns": ns, "checkpoint_id": row.checkpoint_id}},
            checkpoint={**checkpoint, "channel_values": values},
            metadata=metadata,
            pending_writes=[(w.task_id, w.channel, self.serde.loads_typed((w.type, bytes(w.value)))) for w in writes],
            parent_config={"configurable": {"thread_id": thread_id, "checkpoint_ns": ns,
                                            "checkpoint_id": row.parent_id}} if row.parent_id else None)


def _thread(config: RunnableConfig) -> tuple[str, str]:
    conf = config["configurable"]
    return str(conf["thread_id"]), str(conf.get("checkpoint_ns", ""))
