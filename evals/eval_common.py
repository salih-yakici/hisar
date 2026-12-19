"""Ölçüm betiklerinin küçük ortak yardımcıları (saf; motor ve ağ yok): Türkçe katlama, kapı satırı ve durum metni,
yüzde biçimi, yargıç istemi dosyası. Tek kopya (§6 madde 0): `team_bench`, `planning_scoring`, `presentation_check`
ve iki koşucu buradan alır."""
from __future__ import annotations

from pathlib import Path
from typing import NamedTuple


def fold(text: str) -> str:
    """Türkçe büyük / küçük harf duyarsız karşılaştırma için."""
    return text.replace("İ", "i").replace("I", "ı").lower()


class Gate(NamedTuple):
    """Kapı satırı. `ok` None: kapı satırında ölçülemedi (geçti sayılmaz); `info` True: bilgi satırı (kapı değil)."""

    label: str
    ok: bool | None
    value: str
    info: bool = False


def info(label: str, value: str) -> Gate:
    return Gate(label, None, value, info=True)


def status(gate: Gate) -> str:
    """Rapordaki durum: bilgi satırı ayrı; ölçülemeyen kapı satırı "ÖLÇÜLEMEDİ" (bilgi gibi okunmaz)."""
    if gate.info:
        return "bilgi"
    if gate.ok is None:
        return "ÖLÇÜLEMEDİ"
    return "GEÇTİ" if gate.ok else "KALDI"


def pct(value: float | None) -> str:
    return "—" if value is None else f"%{100 * value:.1f}"


def judge_template(path: Path) -> tuple[str, str]:
    """Yargıç istemi ve sürümü; başlık yorumu (`<!-- … Sürüm: n. … -->`) modele gitmez."""
    head, _, body = path.read_text(encoding="utf-8").partition("-->")
    version = head.split("Sürüm:", 1)[1].split(".", 1)[0].strip() if "Sürüm:" in head else "?"
    return body.strip(), version
