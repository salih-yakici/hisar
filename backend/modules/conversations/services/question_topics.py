"""Soru konuları gece işi (ADR-033): kurum açtıysa — eskiyen soruları sil, maskeli sorulara gömme vektörü,
asistan başına benzer soruları grupla, en az `min_people` farklı kişinin sorduğu konuları yaz.

Gömme sistem anahtarıyla (ADR-009 istisnası, indeksleme gibi platform maliyeti). Konu başlığı kümenin ilk
(tohum) sorusudur — maskeli; konu en az k kişiye ait olduğundan tek kişiye bağlanmaz. Soru içeriği loglanmaz.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Any
from uuid import UUID

from modules.conversations.domain.question_insights import TOPIC_LIMIT
from modules.conversations.ports import QuestionEmbedder, QuestionScope
from modules.platform.contract import TenantDirectory

log = logging.getLogger("hisar.question_topics")


@dataclass(frozen=True)
class TopicSettings:
    retention: timedelta = timedelta(days=30)
    min_people: int = 5
    similarity: float = 0.80          # kosinüs benzerliği; uzaklık eşiği = 1 − benzerlik
    sample: int = 1000                # asistan başına en son N soru (gece işinin süresi sınırlı)
    embed_per_run: int = 2000
    embed_batch: int = field(kw_only=True)       # kısıt embed_batch_size (_GLOBAL)


@dataclass
class TopicReport:
    tenants: int = 0
    purged: int = 0
    embedded: int = 0
    topics: int = 0
    errors: list[str] = field(default_factory=list[str])


def cluster(order: list[UUID], neighbours: dict[UUID, list[UUID]]) -> list[list[UUID]]:
    """Açgözlü tek geçiş: sırayla, henüz atanmamış her soru kendi komşularıyla (atanmamış olanlar) küme olur."""
    assigned: set[UUID] = set()
    clusters: list[list[UUID]] = []
    for qid in order:
        if qid in assigned:
            continue
        members = [n for n in neighbours.get(qid, [qid]) if n not in assigned] or [qid]
        if qid not in members:
            members.insert(0, qid)
        assigned.update(members)
        clusters.append(members)
    return clusters


class QuestionTopicsJob:
    def __init__(self, directory: TenantDirectory, scope: QuestionScope, embedder: QuestionEmbedder,
                 settings: TopicSettings) -> None:
        self._dir, self._scope, self._embedder, self._s = directory, scope, embedder, settings

    async def run(self) -> TopicReport:
        report = TopicReport()
        for tenant_id in await self._dir.tenant_ids():
            try:
                await self._tenant(tenant_id, report)
            except Exception as exc:
                report.errors.append(type(exc).__name__)
                log.warning("question_topics.tenant_failed", extra={"tenant_id": str(tenant_id)}, exc_info=True)
        log.info("question_topics.done", extra={"tenants": report.tenants, "purged": report.purged,
                                                "embedded": report.embedded, "topics": report.topics})
        return report

    async def _tenant(self, tenant_id: UUID, report: TopicReport) -> None:
        async with self._scope(tenant_id) as store:
            if not await store.enabled():
                return
            report.tenants += 1
            report.purged += await store.purge(self._s.retention)
            pending = await store.unembedded(self._s.embed_per_run)
        for i in range(0, len(pending), self._s.embed_batch):
            batch = pending[i:i + self._s.embed_batch]
            vectors = await self._embedder.embed_questions([q for _, q in batch], tenant_id)
            async with self._scope(tenant_id) as store:
                for (qid, _), vector in zip(batch, vectors, strict=True):
                    await store.set_embedding(qid, vector)
            report.embedded += len(batch)
        async with self._scope(tenant_id) as store:
            for slug in await store.assistants():
                rows = await store.recent(slug, self._s.sample)
                by_id = {r["id"]: r for r in rows}
                neighbours = {r["id"]: [n for n in await store.neighbours(slug, r["id"], 1 - self._s.similarity,
                                                                          self._s.sample) if n in by_id]
                              for r in rows}
                topics: list[dict[str, Any]] = []
                for members in cluster([r["id"] for r in rows], neighbours):
                    people = {by_id[m]["person"] for m in members}
                    if len(people) < self._s.min_people:
                        continue                         # k-anonimlik: az kişinin sorusu görünmez
                    topics.append({"label": by_id[members[0]]["question"], "questions": len(members),
                                   "people": len(people), "not_found": sum(by_id[m]["not_found"] for m in members)})
                topics.sort(key=lambda t: (-t["people"], -t["questions"]))
                await store.replace_topics(slug, topics[:TOPIC_LIMIT])
                report.topics += len(topics[:TOPIC_LIMIT])
