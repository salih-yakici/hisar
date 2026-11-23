"""Alma hattı servis kuralları — sahte port'larla (DB, nesne deposu, LiteLLM yok)."""
import uuid
from contextlib import asynccontextmanager

import pytest

from hisar_core.limits import Limit
from modules.knowledge.adapters.parsers import parse
from modules.knowledge.ports import ClaimedDocument, EmbeddingUnavailableError, LockedDocument
from modules.knowledge.services.ingest_service import IngestService, Outcome, Throttle
from tests.modules.knowledge.pdf_builder import scanned_pdf

T = uuid.uuid4()
TEXT = ("MADDE 1 Konu\nBu sözleşme hizmet şartlarını düzenler.\n\n"
        "MADDE 2 Süre\nSözleşme bir yıl geçerlidir.\n").encode()


class FakeJobs:
    def __init__(self):
        self.docs = {}            # id → dict
        self.completed, self.failed, self.pending = [], [], []
        self.other_chunks = 0
        self.supersede = False

    def add(self, filename="s.txt", key="k/v1", version=1, attempts=0):
        doc_id = uuid.uuid4()
        self.docs[doc_id] = {"filename": filename, "key": key, "version": version, "status": "pending",
                             "attempts": attempts}
        return doc_id

    async def claim(self, document_id, version):
        d = self.docs.get(document_id)
        if not d or d["version"] != version or d["status"] != "pending":
            return None
        d["status"], d["attempts"] = "processing", d["attempts"] + 1
        return ClaimedDocument(document_id, uuid.uuid4(), d["filename"], d["key"], version, ("ik",), d["attempts"])

    @property
    def index(self):
        return self

    async def count_active(self, exclude_document):
        return self.other_chunks

    async def lock_processing(self, doc):
        return None if self.supersede else LockedDocument(doc.acl_groups, True)

    async def replace(self, document_id, collection_id, version, acl_groups, chunks, embeddings, model, active=True):
        self.completed.append((document_id, chunks, embeddings, model))

    async def mark_ready(self, doc, page_count, chunk_count):
        self.docs[doc.id]["status"] = "ready"

    async def claimed(self, document_id, version):
        d = self.docs.get(document_id)
        if not d or d["version"] != version or d["status"] != "processing":
            return None
        return ClaimedDocument(document_id, uuid.uuid4(), d["filename"], d["key"], version, ("ik",), d["attempts"])

    async def fail(self, document_id, version, code):
        self.failed.append((document_id, code))
        self.docs[document_id]["status"] = "failed"


class FakeStore:
    def __init__(self, objects):
        self.objects = dict(objects)
        self.deleted = []

    async def read(self, key):
        return self.objects[key]

    async def document_objects(self, tenant_id):
        return {}

    async def delete(self, keys):
        self.deleted += keys


class FakeEmbedder:
    model = "bge-m3"

    def __init__(self, fail_times=0):
        self.calls, self.fail_times = [], fail_times

    async def embed(self, texts, tenant_id, document_id):
        if self.fail_times:
            self.fail_times -= 1
            raise EmbeddingUnavailableError("zaman aşımı")
        self.calls.append((texts, tenant_id))
        return [[0.0] * 1024 for _ in texts]


class FakeGauge:
    def __init__(self, depths=()):
        self.depths = list(depths)

    async def queue_depth(self):
        return self.depths.pop(0) if self.depths else None


class FakeLimits:
    def __init__(self, chunks=200_000):
        self.chunks = chunks

    async def effective(self, tenant_id):
        return {Limit.CHUNKS_PER_TENANT: self.chunks, Limit.ARCHIVE_MAX_UNPACKED_BYTES: 1 << 20,
                Limit.ARCHIVE_MAX_MEMBERS: 100}


def _svc(jobs, store, embedder=None, gauge=None, limits=None, batch=32):
    @asynccontextmanager
    async def scope(tenant_id):
        yield jobs
    return IngestService(scope, store, embedder or FakeEmbedder(), gauge or FakeGauge(), limits or FakeLimits(),
                         Throttle(batch, 0, 20, max_waits=3, wait_s=0), parse)


async def _process(svc, jobs, doc, version=1):
    """İş akışının sırası: sahiplenme (DBOS transaction'ı) → indeksleme adımı."""
    await jobs.claim(doc, version)
    return await svc.index(T, doc, version)


async def test_text_document_becomes_ready_with_heading_paths():
    jobs, store, embedder = FakeJobs(), FakeStore({"k/v1": TEXT}), FakeEmbedder()
    doc = jobs.add()
    assert await _process(_svc(jobs, store, embedder), jobs, doc, 1) is Outcome.READY
    _, chunks, embeddings, model = jobs.completed[0]
    assert [c.heading_path for c in chunks] == [("MADDE 1 Konu",), ("MADDE 2 Süre",)]
    assert len(embeddings) == 2 and model == "bge-m3"
    assert embedder.calls[0][0][0].startswith("MADDE 1 Konu\n") and embedder.calls[0][1] == T


async def test_scanned_pdf_fails_with_reason():
    jobs, store = FakeJobs(), FakeStore({"k/v1": scanned_pdf()})
    doc = jobs.add(filename="tarama.pdf")
    assert await _process(_svc(jobs, store), jobs, doc, 1) is Outcome.FAILED
    assert jobs.failed == [(doc, "scanned_pdf")]


async def test_zip_bomb_fails_before_parsing():
    """Yüklemede atlatılsa da (eski kayıt, sınır düşürüldü) işçi açmadan reddeder."""
    import io
    import zipfile

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr("word/document.xml", b"0" * (2 << 20))
    jobs, store = FakeJobs(), FakeStore({"k/v1": buf.getvalue()})
    doc = jobs.add(filename="bomba.docx")
    assert await _process(_svc(jobs, store), jobs, doc, 1) is Outcome.FAILED
    assert jobs.failed == [(doc, "archive_too_large")]


async def test_chunk_limit():
    jobs, store = FakeJobs(), FakeStore({"k/v1": TEXT})
    jobs.other_chunks = 9
    doc = jobs.add()
    assert await _process(_svc(jobs, store, limits=FakeLimits(chunks=10)), jobs, doc) is Outcome.FAILED
    assert jobs.failed == [(doc, "chunk_limit_reached")]


async def test_embedding_outage_is_raised_for_the_workflow_to_retry():
    """Gömme yanıtsız: adım yükselir (DBOS yeniden dener), doküman processing'de kalır; yeniden denemede biter."""
    jobs, store, embedder = FakeJobs(), FakeStore({"k/v1": TEXT}), FakeEmbedder(fail_times=1)
    doc = jobs.add()
    svc = _svc(jobs, store, embedder)
    with pytest.raises(EmbeddingUnavailableError):
        await _process(svc, jobs, doc)
    assert jobs.docs[doc]["status"] == "processing" and jobs.failed == []
    assert await svc.index(T, doc, 1) is Outcome.READY        # aynı sahiplenmeyle yeniden deneme


async def test_stale_or_taken_job_is_skipped():
    jobs, store = FakeJobs(), FakeStore({"k/v1": TEXT})
    doc = jobs.add(version=2)
    assert await _process(_svc(jobs, store), jobs, doc, 1) is Outcome.SKIPPED      # eski sürümün işi
    assert await _process(_svc(jobs, store), jobs, uuid.uuid4(), 1) is Outcome.SKIPPED   # silinmiş doküman


async def test_superseded_during_processing_is_skipped_without_cleanup():
    jobs, store = FakeJobs(), FakeStore({"k/v1": TEXT})
    jobs.supersede = True
    doc = jobs.add()
    assert await _process(_svc(jobs, store), jobs, doc, 1) is Outcome.SKIPPED and store.deleted == []


async def test_batches_and_waits_for_gpu_queue():
    text = "\n\n".join(f"MADDE {i} Başlık\nİçerik {i}." for i in range(1, 6)).encode()
    jobs, store, embedder = FakeJobs(), FakeStore({"k/v1": text}), FakeEmbedder()
    gauge = FakeGauge(depths=[50, 30, 5, 0, 0])            # ilk partiden önce iki kez bekler
    doc = jobs.add()
    assert await _process(_svc(jobs, store, embedder, gauge, batch=2), jobs, doc, 1) is Outcome.READY
    assert [len(c[0]) for c in embedder.calls] == [2, 2, 1] and gauge.depths == []
