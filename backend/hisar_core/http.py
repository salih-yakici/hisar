"""HTTP uçlarının paylaşılan parametreleri (DZ4 §F, §G; ANAYASA §5)."""
from __future__ import annotations

from typing import Annotated

from fastapi import Header

IDEMPOTENCY_KEY_MIN, IDEMPOTENCY_KEY_MAX = 8, 200

IdempotencyKey = Annotated[str | None, Header(alias="Idempotency-Key", min_length=IDEMPOTENCY_KEY_MIN,
                                              max_length=IDEMPOTENCY_KEY_MAX)]
"""`Idempotency-Key` başlığı (8–200 karakter): aynı anahtarla gelen tekrar yeni kaynak açmaz. Kullanım:
`idempotency_key: IdempotencyKey = None`; kısa / uzun anahtar FastAPI doğrulamasıyla 422 `validation_error`."""
