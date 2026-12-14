"""conversations sözleşme sahtesi: `FakeStorageMasker` (paket: `tests/contracts/conversations/fakes/__init__.py`)."""
from __future__ import annotations

import re
from collections.abc import Callable

from hisar_core.json_values import as_object
from modules.guard.domain.policy import floor_from_json, rules_from_json


class FakeStorageMasker:
    """`StorageMasker`: koruma paketinin iki deseni (TCKN biçiminde 11 hane, e-posta) ve kurumun `kelime` kuralları
    (büyük / küçük harf duyarsız), hepsi MASKE kipinde; işaretler gerçek paketinkiyle aynı (`[TCKN_REDACTED]`,
    `[EPOSTA_REDACTED]`, `[KEYWORD_REDACTED]`). Kurumun kuralları çağıranın işleminden okunur: guard'ın varsayılan
    koruma profili ∪ taban (`uow.guard_profiles`, `uow.guard_floor`; KS adım 17); metin maskelemeden önce ve sonra en
    çok `limit` karaktere kısalır."""

    _PATTERNS = ((re.compile(r"(?<!\d)[1-9]\d{10}(?!\d)"), "[TCKN_REDACTED]"),
                 (re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"), "[EPOSTA_REDACTED]"))

    def __init__(self) -> None:
        self.calls = 0                                      # kaç kez kurumun kuralı okundu

    async def for_tenant(self, uow) -> Callable[[str, int], str]:
        self.calls += 1
        profile, floor = await uow.guard_profiles.get_default(), await uow.guard_floor.get()
        custom = [*(rules_from_json(as_object(profile.policy).get("rules")).custom if profile else ()),
                  *(floor_from_json(floor.rules).custom if floor else ())]
        words = [c.value for c in custom if c.kind == "keyword"]

        def mask(text: str, limit: int) -> str:
            out = text[:limit]
            for word in words:
                out = re.sub(re.escape(word), "[KEYWORD_REDACTED]", out, flags=re.IGNORECASE)
            for pattern, token in self._PATTERNS:
                out = pattern.sub(token, out)
            return out[:limit]
        return mask
