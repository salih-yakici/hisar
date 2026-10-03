"""Asistana sor (docs/03 › Asistana sor): ileti doğrulama ve cevap biçimi."""
from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from hisar_core.errors import AppError

MAX_MESSAGES = 20
MAX_CONTENT = 4000
PORTAL_ASSISTANT = "assistant:dokuman-asistani"


@dataclass(frozen=True)
class ChatMessage:
    role: str          # user | assistant
    content: str


@dataclass(frozen=True)
class ChatSource:
    n: int
    document_id: UUID
    filename: str
    heading_path: tuple[str, ...]
    page_from: int | None


@dataclass(frozen=True)
class ChatStep:
    tool: str
    arguments: dict
    ok: bool


@dataclass(frozen=True)
class ChatAnswer:
    answer: str
    sources: tuple[ChatSource, ...]
    steps: tuple[ChatStep, ...]


def clean_messages(messages: list[ChatMessage]) -> list[ChatMessage]:
    if not messages or len(messages) > MAX_MESSAGES:
        raise AppError("validation_error", 422, f"1–{MAX_MESSAGES} ileti gönderilmeli")
    out = []
    for m in messages:
        content = m.content.strip()
        if m.role not in ("user", "assistant") or not content or len(content) > MAX_CONTENT:
            raise AppError("validation_error", 422, f"İleti boş olamaz, en fazla {MAX_CONTENT} karakter")
        out.append(ChatMessage(m.role, content))
    if out[-1].role != "user":
        raise AppError("validation_error", 422, "Son ileti kullanıcıdan gelmeli")
    return out
