"""Telefon numarası kuralı (TEL, ADR-106): yalnızca rakam, 3–15 hane, ilk hane 1–9. Asterisk dialplan deseni de bu
(V1): 0 ile başlayan numara atanırsa aranamazdı. Veritabanında aynı kural CHECK olarak durur (göç 0119)."""
from __future__ import annotations

import re

from hisar_core.errors import AppError

NUMBER = re.compile(r"[1-9][0-9]{2,14}")
ACTOR_MAX = 200
PHONE_NUMBER_TAKEN = ("phone_number_taken", 409, "Bu telefon numarası başka bir kuruma atanmış")


def is_number(raw: str) -> bool:
    return NUMBER.fullmatch(raw) is not None


def clean_number(raw: str) -> str:
    number = raw.strip()
    if not is_number(number):
        raise AppError("validation_error", 422, "Numara 3–15 hane rakam olmalı ve 0 ile başlamamalı")
    return number


def clean_actor(raw: str) -> str:
    actor = raw.strip()
    if not 1 <= len(actor) <= ACTOR_MAX:
        raise AppError("validation_error", 422, f"İşlemi yapan boş olamaz, en çok {ACTOR_MAX} karakter")
    return actor
