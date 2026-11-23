"""Soru konuları gece işi (ADR-033): kümeleme, k-anonimlik, kapalı kurum atlanır."""
from contextlib import asynccontextmanager
from uuid import uuid4

from modules.conversations.services.question_topics import QuestionTopicsJob, TopicSettings, cluster


def test_cluster_assigns_each_question_once():
    a, b, c, d = uuid4(), uuid4(), uuid4(), uuid4()
    groups = cluster([a, b, c, d], {a: [a, b], b: [b, a, c], c: [c, b], d: [d]})
    assert groups == [[a, b], [c], [d]]


class Store:
    def __init__(self, enabled, rows, groups):
        self.on, self.rows, self.groups, self.written, self.embedded = enabled, rows, groups, {}, []

    async def enabled(self):
        return self.on

    async def purge(self, older_than):
        return 0

    async def unembedded(self, limit):
        return [(r["id"], r["question"]) for r in self.rows if r["id"] not in self.embedded][:limit]

    async def set_embedding(self, qid, vector):
        self.embedded.append(qid)

    async def assistants(self):
        return ["ik"]

    async def recent(self, slug, limit):
        return self.rows

    async def neighbours(self, slug, qid, max_distance, limit):
        return next(g for g in self.groups if qid in g)

    async def replace_topics(self, slug, topics):
        self.written[slug] = topics


class Embedder:
    async def embed_questions(self, texts, tenant_id):
        return [[0.0] * 3 for _ in texts]


class Directory:
    def __init__(self, ids):
        self.ids = ids

    async def tenant_ids(self):
        return self.ids


async def test_only_topics_with_enough_people_are_written():
    rows, five, four = [], [], []
    for i in range(5):                                       # 5 farklı kişi, 6 soru → görünür
        five.append(r := {"id": uuid4(), "person": f"p{i}", "question": "Yıllık izin kaç gün?", "not_found": i < 2})
        rows.append(r)
    five.append(r := {"id": uuid4(), "person": "p0", "question": "İzin kaç gün?", "not_found": False})
    rows.append(r)
    for i in range(4):                                       # 4 kişi → k=5 altında, gizli
        four.append(r := {"id": uuid4(), "person": f"q{i}", "question": "Maaş ne zaman?", "not_found": False})
        rows.append(r)
    groups = [[r["id"] for r in five], [r["id"] for r in four]]
    stores = {"acik": Store(True, rows, groups), "kapali": Store(False, rows, groups)}

    @asynccontextmanager
    async def scope(tenant_id):
        yield stores[tenant_id]

    report = await QuestionTopicsJob(Directory(["acik", "kapali"]), scope, Embedder(), TopicSettings(embed_batch=32)).run()
    (topic,) = stores["acik"].written["ik"]
    assert (topic["label"], topic["questions"], topic["people"], topic["not_found"]) == (
        "Yıllık izin kaç gün?", 6, 5, 2)
    assert stores["kapali"].written == {} and stores["kapali"].embedded == []
    assert report.tenants == 1 and report.embedded == len(rows)
