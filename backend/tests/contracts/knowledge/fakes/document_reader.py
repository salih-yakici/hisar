"""knowledge sözleşme sahtesi: `FakeDocumentReader` (paket: `tests/contracts/knowledge/fakes/__init__.py`)."""
from __future__ import annotations

from modules.knowledge.contract import (
    DocumentUnreadableError,
)


class FakeDocumentReader:
    """`DocumentReader`: yalnızca metin türleri (MD, TXT). Tür uzantı (büyük / küçük harf fark etmez) ve içerikle
    (NUL baytı yok, UTF-8) tanınır; bozuk UTF-8 Türkçe kod sayfasıyla (cp1254) okunur; metin olduğu gibi, sonundaki
    boşluk atılır. Diğer türler `DocumentUnreadableError("parse_failed")` (ayrıştırıcı yok)."""

    _TEXT = {".md": "md", ".markdown": "md", ".txt": "txt"}

    def detect(self, filename, file):
        name = filename.rsplit("/", 1)[-1].lower()
        kind = self._TEXT.get(name[name.rfind("."):] if "." in name else "")
        file.seek(0)
        head = file.read(8192)
        file.seek(0)
        if kind is None or b"\x00" in head:
            return None
        try:
            head.decode("utf-8")
        except UnicodeDecodeError as exc:
            if exc.start < len(head) - 3:
                return None
        return kind

    def plain_text(self, kind, data):
        if kind not in ("md", "txt"):
            raise DocumentUnreadableError("parse_failed")
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            text = data.decode("cp1254", errors="replace")
        return text.strip()
