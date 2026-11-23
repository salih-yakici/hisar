"""conversations sözleşme sahtesi: `FakeStorageMasker` (paket: `tests/contracts/conversations/fakes/__init__.py`)."""
from __future__ import annotations

import re
from collections.abc import Callable


class FakeStorageMasker:
    """`StorageMasker`: koruma paketinin iki deseni (TCKN biçiminde 11 hane, e-posta) ve kurumun `kelime` kuralları
    (büyük / küçük harf duyarsız), hepsi MASKE kipinde; işaretler gerçek paketinkiyle aynı (`[TCKN_REDACTED]`,
    `[EPOSTA_REDACTED]`, `[KEYWORD_REDACTED]`). Kurumun kuralları çağıranın işleminden (`uow.guardrails`) okunur;
    metin maskelemeden önce ve sonra en çok `limit` karaktere kısalır."""

    _PATTERNS = ((re.compile(r"(?<!\d)[1-9]\d{10}(?!\d)"), "[TCKN_REDACTED]"),
                 (re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"), "[EPOSTA_REDACTED]"))

    def __init__(self) -> None:
        self.calls = 0                                      # kaç kez kurumun kuralı okundu

    async def for_tenant(self, uow) -> Callable[[str, int], str]:
        self.calls += 1
        stored = await uow.guardrails.get()
        words = [c.value for c in (stored[0].custom if stored else ()) if c.kind == "keyword"]

        def mask(text: str, limit: int) -> str:
            out = text[:limit]
            for word in words:
                out = re.sub(re.escape(word), "[KEYWORD_REDACTED]", out, flags=re.IGNORECASE)
            for pattern, token in self._PATTERNS:
                out = pattern.sub(token, out)
            return out[:limit]
        return mask
