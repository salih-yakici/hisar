"""Toplu işin dış biçimi (SES S5): genel API (`/v1/audio/batches`) ve portal (`/api/voice/batches`) aynı şemayı
kullanır."""
from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from modules.voice.contract import Batch, BatchDraft, BatchItem


class BatchIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    language: str | None = Field(default="tr", max_length=5)     # tr · en · null (algıla)
    questions: list[str] = Field(default_factory=list, max_length=10)
    night: bool = False                                          # gece penceresinde işle

    def draft(self) -> BatchDraft:
        return BatchDraft(self.name, self.language, tuple(self.questions), self.night)


class AnswerOut(BaseModel):
    question: str
    answer: str


class BatchItemOut(BaseModel):
    id: UUID
    filename: str
    size: int
    status: str                 # pending · done · failed · canceled
    error_code: str | None
    duration_s: float | None
    summary: str | None
    sentiment: str | None       # olumlu · notr · olumsuz
    topics: list[str]
    answers: list[AnswerOut]
    truncated: bool
    processed_at: datetime | None


class BatchOut(BaseModel):
    id: UUID
    name: str
    channel: str                # api · portal
    status: str                 # draft · waiting_window · queued · running · done · failed · canceled
    language: str | None
    questions: list[str]
    night: bool
    created_by: str
    files: int
    done: int
    failed: int
    error_code: str | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    not_before: datetime | None


class BatchDetailOut(BatchOut):
    items: list[BatchItemOut]


def batch_out(b: Batch) -> BatchOut:
    return BatchOut(**_fields(b))


def detail_out(b: Batch, items: list[BatchItem]) -> BatchDetailOut:
    return BatchDetailOut(**_fields(b), items=[item_out(i) for i in items])


def item_out(i: BatchItem) -> BatchItemOut:
    return BatchItemOut(id=i.id, filename=i.filename, size=i.size, status=i.status, error_code=i.error_code,
                        duration_s=i.duration_s, summary=i.summary, sentiment=i.sentiment, topics=list(i.topics),
                        answers=[AnswerOut(question=q, answer=a) for q, a in i.answers], truncated=i.truncated,
                        processed_at=i.processed_at)


def _fields(b: Batch) -> dict:
    return {"id": b.id, "name": b.name, "channel": b.channel, "status": b.status, "language": b.language,
            "questions": list(b.questions), "night": b.night, "created_by": b.created_by, "files": b.files,
            "done": b.done, "failed": b.failed, "error_code": b.error_code, "created_at": b.created_at,
            "started_at": b.started_at, "finished_at": b.finished_at, "not_before": b.not_before}
