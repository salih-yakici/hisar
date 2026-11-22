"""`VectorIndex`'in pgvector uygulaması (§15.6, M2 adım 3): `chunks` tablosuna dokunan arama ve yazma SQL'i yalnızca
burada. Çağıranın transaction'ında (RLS bağlamı) + her sorguda açık tenant_id (ANAYASA §7.1). Arama için
`PgVectorIndexScope` kendi tenant_session'ını açar; alma hattı doküman işiyle aynı transaction'ı verir.
"""
from __future__ import annotations

from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core.db import tenant_session
from modules.knowledge.domain.chunking import Chunk
from modules.knowledge.domain.search import Hit, RankList, SearchQuery

# Ortak süzgeç: kiracı, koleksiyon, etkin sürüm, koleksiyon ACL'i ve parça ACL'i (docs/06 › Filtreler)
_FROM = """
    FROM chunks c
    JOIN collections col ON col.tenant_id = c.tenant_id AND col.id = c.collection_id
"""
_WHERE = """
   WHERE c.tenant_id = :t AND col.tenant_id = :t
     AND c.collection_id = ANY(:cids) AND c.is_active AND col.archived_at IS NULL
     AND (cardinality(col.allowed_groups) = 0
          OR (col.allowed_groups || col.view_groups || col.edit_groups || col.delete_groups) && CAST(:groups AS text[]))
     AND (cardinality(c.acl_groups) = 0 OR c.acl_groups && CAST(:groups AS text[]))
"""

_VECTOR = text(f"SELECT c.id {_FROM} {_WHERE} ORDER BY c.embedding <=> CAST(:vec AS vector) LIMIT :n")

# Terimler VEYA'lanır: doğal dil sorusunda tüm kelimelerin geçmesi beklenmez; sıralamayı ts_rank_cd yapar.
# turkish: Snowball kökleri. simple: köksüz sütunda ilk 5 harf önek eşleşmesi (F5) — kökleyicinin
# kaçırdığı çekimleri yakalar: "izin" → 'izin':* "izinler"i bulur, turkish'te iz ≠ izin (docs/06 › Arama).
# 3 harften kısa kelimeler önek olarak her şeyle eşleşir; alınmaz.
_TSQUERY = {
    RankList.TURKISH: "replace(plainto_tsquery('turkish', :q)::text, '&', '|')",
    RankList.SIMPLE: ("(SELECT coalesce(string_agg(quote_literal(left(lexeme, 5)) || ':*', ' | '), '') "
                      "FROM unnest(to_tsvector('simple', :q)) WHERE length(lexeme) >= 3)"),
}
_COLUMN = {RankList.TURKISH: "tsv", RankList.SIMPLE: "tsv_simple"}


def _fts_sql(name: RankList) -> text:
    column, config = _COLUMN[name], name.value
    return text(f"""
        WITH q AS (SELECT {_TSQUERY[name]} AS s)
        SELECT c.id {_FROM} {_WHERE}
           AND (SELECT s FROM q) <> ''
           AND c.{column} @@ to_tsquery('{config}', (SELECT s FROM q))
         ORDER BY ts_rank_cd(c.{column}, to_tsquery('{config}', (SELECT s FROM q))) DESC, c.id
         LIMIT :n
    """)


_FTS_SQL = {name: _fts_sql(name) for name in _COLUMN}

_LOAD = text(f"""
    SELECT c.id, c.content, c.document_id, d.filename, c.heading_path, c.page_from, c.page_to
      {_FROM}
      JOIN documents d ON d.tenant_id = c.tenant_id AND d.id = c.document_id
      {_WHERE}
       AND d.tenant_id = :t AND c.id = ANY(:ids)
""")


def _vector(values: list[float]) -> str:
    return "[" + ",".join(f"{v:.7g}" for v in values) + "]"


_INSERT = text("""
    INSERT INTO chunks (tenant_id, collection_id, document_id, document_version, ordinal, content,
                        heading_path, page_from, page_to, acl_groups, embedding, embedding_model, is_active)
    VALUES (:t, :c, :d, :v, :o, :content, :hp, :pf, :pt, :acl, CAST(:e AS vector), :m, :active)
""")


class PgVectorIndex:
    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    # --- arama -----------------------------------------------------------------------------------------------
    def _params(self, query: SearchQuery) -> dict:
        return {"t": self._t, "cids": list(query.collection_ids), "groups": list(query.user_groups)}

    async def ranked(self, query: SearchQuery, vector: list[float] | None, per_list: int) -> dict[RankList, list[UUID]]:
        params = self._params(query) | {"n": per_list}
        out: dict[RankList, list[UUID]] = {}
        if vector is not None and RankList.VECTOR in query.lists:
            # Süzgeçli HNSW: aday kümesi süzgeçten sonra boşalmasın (pgvector ≥ 0.8)
            await self._s.execute(text("SET LOCAL hnsw.iterative_scan = strict_order"))
            await self._s.execute(text("SET LOCAL hnsw.ef_search = 100"))
            rows = await self._s.execute(_VECTOR, params | {"vec": _vector(vector)})
            out[RankList.VECTOR] = [r.id for r in rows]
        for name, sql in _FTS_SQL.items():
            if name in query.lists:
                out[name] = [r.id for r in await self._s.execute(sql, params | {"q": query.text})]
        return out

    async def load(self, query: SearchQuery, chunk_ids: list[UUID]) -> dict[UUID, Hit]:
        if not chunk_ids:
            return {}
        rows = await self._s.execute(_LOAD, self._params(query) | {"ids": chunk_ids})
        return {r.id: Hit(r.id, r.content, r.document_id, r.filename, tuple(r.heading_path or ()),
                          r.page_from, r.page_to) for r in rows}

    # --- yazma (alma hattı, koleksiyon erişimi) ---------------------------------------------------------------
    async def replace(self, document_id: UUID, collection_id: UUID, version: int, acl_groups: Sequence[str],
                      chunks: list[Chunk], embeddings: list[list[float]], model: str, active: bool = True) -> None:  # noqa: FBT001, FBT002 DZ2 taban (ADR-094)
        """Dokümanın bütün parçaları yeni sürümünkilerle aynı işlemde yer değiştirir: aramada boşluk veya karışım
        olmaz. `active=False`: doküman bu arada Silinenler'e taşındı, parçalar aranmaz (geri alınınca açılır)."""
        await self._s.execute(text("DELETE FROM chunks WHERE tenant_id = :t AND document_id = :d"),
                              {"t": self._t, "d": document_id})
        if chunks:
            await self._s.execute(_INSERT, [
                {"t": self._t, "c": collection_id, "d": document_id, "v": version, "o": i, "content": ch.content,
                 "hp": list(ch.heading_path) or None, "pf": ch.page_from, "pt": ch.page_to, "acl": list(acl_groups),
                 "e": _vector(emb), "m": model, "active": active}
                for i, (ch, emb) in enumerate(zip(chunks, embeddings, strict=True))])

    async def count_active(self, exclude_document: UUID) -> int:
        return (await self._s.execute(text(
            "SELECT count(*) FROM chunks WHERE tenant_id = :t AND is_active AND document_id <> :d"),
            {"t": self._t, "d": exclude_document})).scalar_one()

    async def set_active(self, document_id: UUID, active: bool, version: int | None = None) -> None:  # noqa: FBT001 DZ2 taban (ADR-094)
        """Silinenler (YT3 K12 c): dokümanın parçaları aramadan çıkar / geri gelir; geri alırken yalnızca `version`."""
        await self._s.execute(text("""
            UPDATE chunks SET is_active = :a
             WHERE tenant_id = :t AND document_id = :d AND (CAST(:v AS int) IS NULL OR document_version = :v)"""),
            {"t": self._t, "d": document_id, "a": active, "v": version})

    async def set_acl(self, collection_id: UUID, groups: Sequence[str]) -> None:
        """Parçalardaki erişim grubu kopyası koleksiyonla aynı işlemde (docs/03): arama süzgeci tutarlı kalır."""
        await self._s.execute(
            text("UPDATE chunks SET acl_groups = :g WHERE tenant_id = :t AND collection_id = :id"),
            {"t": self._t, "id": collection_id, "g": list(groups)})


class PgVectorIndexScope:
    """Arama: kiracının RLS bağlamında tek transaction'da index."""

    def __init__(self, sessions: async_sessionmaker[AsyncSession]) -> None:
        self._sessions = sessions

    @asynccontextmanager
    async def __call__(self, tenant_id: UUID) -> AsyncIterator[PgVectorIndex]:
        async with tenant_session(self._sessions, tenant_id) as s:
            yield PgVectorIndex(s, tenant_id)
