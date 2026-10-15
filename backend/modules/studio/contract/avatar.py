"""Asistan avatarı (ADR-039): 40 hazır YZ avatarı (ikon × ton; çizimi ön yüzde) ya da kurumun yüklediği görsel.
Yüklenen görsel sunucuda 256×256 WebP'ye yeniden kodlanır; arayüz her avatarın köşesine "YZ" rozetini koyar —
kullanıcı insanla konuştuğunu sanmasın. Liste ön yüzdeki `src/lib/avatar-presets.json` ile aynı (test denetler)."""
from __future__ import annotations

import re

from hisar_core.errors import AppError

ICONS = ("bot", "bot-mesaj", "kivilcim", "beyin", "islemci", "atom", "yorunge", "mesaj", "ag", "tarama")
TONES = ("lacivert", "turkuaz", "mor", "grafit")
PRESETS = frozenset(f"{i}-{t}" for i in ICONS for t in TONES)
UPLOAD = "upload"

# Yükleme standartları (docs/10 › Avatar): ham dosya ve kabul edilen biçimler
MAX_UPLOAD_BYTES = 1 << 20          # 1 MB
MIN_SIDE = 256
OUTPUT_SIDE = 256
MAX_ASPECT = 1.25                   # en / boy 0,8–1,25 (ortadan kare kırpılır)
STORED_MAX_BYTES = 65_536
FORMATS = ("PNG", "JPEG", "WEBP")

_PRESET = re.compile(r"^preset:([a-z0-9-]{1,40})$")


def clean_preset(value: str) -> str:
    """`preset:<ikon>-<ton>` ya da yalnızca `<ikon>-<ton>` → saklanan biçim."""
    value = value.strip()
    name = value.removeprefix("preset:")
    if not _PRESET.match(f"preset:{name}") or name not in PRESETS:
        raise AppError("avatar_invalid", 422, "Hazır avatar bulunamadı")
    return f"preset:{name}"


BUILTIN = {"genel-asistan": "kivilcim-lacivert", "dokuman-asistani": "tarama-turkuaz"}
PRESET_ORDER = tuple(f"{i}-{t}" for i in ICONS for t in TONES)


def _fnv1a(text: str) -> int:
    """Ön yüzdeki `hashSeed` ile aynı (JS `Math.imul` 32 bit, UTF-16 kod birimleri)."""
    h = 2166136261
    for unit in text.encode("utf-16-le").hex(" ", 2).split():
        code = int(unit[2:] + unit[:2], 16)
        h = ((h ^ code) * 16777619) & 0xFFFFFFFF
    return h


def default_preset(seed: str) -> str:
    """Avatar seçilmemiş asistanın addan türetilen hazır avatarı — ön yüzdeki `defaultAvatar` ile aynı."""
    return BUILTIN.get(seed) or PRESET_ORDER[_fnv1a(seed) % len(PRESET_ORDER)]
