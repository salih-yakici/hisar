"""Koşu ayrıntısına yazılacak metin (KAY, ADR-112): ham metin kesilir, kesim noktasından önceki kişisel veri ve sırlar
gizlenir. Saf; metin loglanmaz.

- Kişisel veri kurallarının (`mask_spans`) ve `hisar_core.log`'un sır desenlerinin (`secret_spans`) aralıkları AYNI ham
  metinde bulunur, çakışanlar birleşir, birleşik aralığın tamamı gizlenir (Ş1): biri ötekinin değerini parçalayamaz.
- Kesim noktası ham metindedir (K6), maskelenmiş uzunluğa bakılmaz; sonuç etiketlerle sınırdan uzun olabilir. Nokta
  bir aralığın içindeyse aralığın başına, sözcüğün ortasındaysa sözcüğün başına çekilir (Ş2). Sözcük ayıracı: boşluk,
  `, ; { }`. Sınırsız uzayabilen desenlerin (e-posta, tırnaksız sır) hiçbirinin değerinde bunlar geçmez ya da değer
  görülen metnin sonuna kadar tek aralıktır; ötekiler `CUT_PADDING`'den kısadır ve bütün görülür.
- Güvenli nokta yoksa metin yazılmaz, `dropped` döner ("kısaltılamadı")."""
from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from hisar_core.log import secret_spans
from modules.guard.contract.rules import Pack, RuleSet, mask_spans

CUT_PADDING = 500                     # sınırdan sonra bakılan ham metin: yarım kalan değer bütün görülsün
SECRET_MASK = "***"
_BREAKS = frozenset(",;{}")


class ExcerptState(StrEnum):
    FULL = "full"
    CUT = "cut"
    DROPPED = "dropped"               # güvenli kesim noktası yok: metin boş


@dataclass(frozen=True)
class Excerpt:
    text: str
    state: ExcerptState


def masked_excerpt(rules: RuleSet, pack: Pack, text: str, limit: int) -> Excerpt:
    window = text[:limit + CUT_PADDING]
    spans = _merged([*mask_spans(rules, pack, window), *((a, b, SECRET_MASK) for a, b in secret_spans(window))])
    whole = len(text) <= limit
    end = len(text) if whole else _cut(window, limit, spans)
    if not end and text:
        return Excerpt("", ExcerptState.DROPPED)
    parts: list[str] = []
    at = 0
    for start, stop, mask in spans:
        if stop > end:
            break
        parts += (window[at:start], mask)
        at = stop
    return Excerpt("".join((*parts, window[at:end])), ExcerptState.FULL if whole else ExcerptState.CUT)


def _merged(spans: list[tuple[int, int, str]]) -> list[tuple[int, int, str]]:
    """Çakışan aralıklar tek aralık; içinde sır varsa etiketi sırrınki, yoksa ilk başlayanınki."""
    out: list[tuple[int, int, str]] = []
    for start, end, mask in sorted(spans):
        if out and start < out[-1][1]:
            first, last, label = out[-1]
            out[-1] = (first, max(last, end), SECRET_MASK if mask == SECRET_MASK else label)
        else:
            out.append((start, end, mask))
    return out


def _cut(window: str, point: int, spans: list[tuple[int, int, str]]) -> int:
    while True:
        inside = next((start for start, end, _ in spans if start < point < end), point)
        if inside == point and (not point or _is_break(window[point - 1]) or _is_break(window[point])):
            return point
        point = inside
        while point and not _is_break(window[point - 1]):
            point -= 1


def _is_break(char: str) -> bool:
    return char.isspace() or char in _BREAKS
