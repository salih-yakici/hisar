"""Akışta cümle cümle denetim (KS, T5): LiteLLM `incremental_diff` her turda birikmiş metni gönderir; servis son
tamamlanmış cümleye kadarını denetler, kalan kuyruğun uzunluğunu `stream_holdback_chars` olarak döner.

- Cümle sonu: `[.!?…]` + boşluk ya da metin sonu, satır sonu. Kuyruk `SEGMENT_MAX_CHARS`'a ulaşınca pencerenin son
  boşluğunda kesilir (boşluk yoksa pencere sonunda); kural eşleşmesi ya da maske etiketi kesimi aşıyorsa kesim
  eşleşmenin başına çekilir (eşleşme kuyruğun başındaysa sonuna). Yarım varlık gönderilmez: sonraki turda tamamlanan
  varlığın maskesi gönderilmiş öneki değiştiremezdi.
- Dönen metin, istemciye gönderilmiş önekin ileri uzantısı olmalı (LiteLLM `stream_transform_underflow`).
- Noktalamasız biten son parça bekletilir; LiteLLM son turda onu bekletmeden gönderir ve servise "son" demez (risk 4):
  kural katmanı bütün metne uygulandığı için o parçayı da denetler, anlam katmanı denetleyemez.
"""
from __future__ import annotations

import hashlib
import re
from collections.abc import Sequence

SEGMENT_MAX_CHARS = 400          # ürün sabiti (docs/05): noktalamasız uzun kuyruk bundan sonra bölünür
JUDGE_CONTEXT_CHARS = 300        # yargıca yeni cümleyle giden önceki bağlam
JUDGE_MAX_CHARS = 6000           # yargıca giden metnin üst sınırı
JUDGE_OVERLAP_CHARS = 1300       # pencereli yargıda örtüşme: bu uzunluğa kadar her parça bir pencerede bütün görünür

_END = re.compile(r"[.!?…](?=\s|$)|\n")
_TAG = re.compile(r"\[[A-Z0-9_]+_REDACTED\]")      # maske etiketi (`LABEL_FORMAT`, `KEYWORD_TAG`) bölünmez
Span = tuple[int, int]


def complete_length(text: str, spans: Sequence[Span] = ()) -> int:
    """Tamamlanmış cümlelerin bittiği yer (sonrasındaki boşluk dahil); kuyruk `SEGMENT_MAX_CHARS`'ı aşarsa pencere
    pencere kesilir (`spans`: kural eşleşmeleri, bölünmez)."""
    end = 0
    for m in _END.finditer(text):
        end = m.end()
    while end < len(text) and text[end].isspace():
        end += 1
    if len(text) - end < SEGMENT_MAX_CHARS:
        return end
    atomic = _merged([*spans, *(m.span() for m in _TAG.finditer(text))])
    while len(text) - end >= SEGMENT_MAX_CHARS:
        end = _cut(text, end, atomic)
    return end


def _merged(spans: Sequence[Span]) -> list[Span]:
    """Örtüşen aralıklar birleşir: kesim tek geçişte yerleşir."""
    out: list[Span] = []
    for s, e in sorted(spans):
        if out and s < out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], e))
        else:
            out.append((s, e))
    return out


def _cut(text: str, start: int, atomic: Sequence[Span]) -> int:
    """Pencerenin son boşluğu (yoksa pencere sonu); bölünen aralık varsa başı (başı pencereden önceyse sonu)."""
    limit = start + SEGMENT_MAX_CHARS
    cut = next((i + 1 for i in range(limit - 1, start, -1) if text[i].isspace()), limit)
    crossing = next(((s, e) for s, e in atomic if s < cut < e), None)
    if crossing is None:
        return cut
    return crossing[0] if crossing[0] > start else crossing[1]


def holdback(text: str, spans: Sequence[Span] = ()) -> int:
    """Bir sonraki tura bekletilecek kuyruk (`stream_holdback_chars`)."""
    return len(text) - complete_length(text, spans)


def new_sentences(text: str, judged: int, spans: Sequence[Span] = ()) -> str:
    """`judged` uzaklığından sonra yeni tamamlanan kısım (yargıca gidecek metin; boşsa yeni cümle yok)."""
    done = complete_length(text, spans)
    return text[judged:done].strip() if done > judged else ""


def judge_context(text: str, judged: int) -> str:
    """Yeni cümlenin önündeki bağlam (`JUDGE_CONTEXT_CHARS`)."""
    return text[max(0, judged - JUDGE_CONTEXT_CHARS):judged]


def extends(sent: str, new: str) -> bool:
    """İleri uzantı kuralı: dönen metin daha önce gönderileni değiştiremez, yalnızca uzatabilir."""
    return new.startswith(sent)


def prefix_digest(text: str, length: int) -> str:
    """Yargılanmış önekin özeti (akış durumu): sonraki tur aynı önekle başlamıyorsa durum geçersiz."""
    return hashlib.sha256(text[:length].encode()).hexdigest()[:32]


def judge_excerpt(text: str, limit: int = JUDGE_MAX_CHARS) -> str:
    """Yargıca giden metin: sınırı aşarsa baştan yarım ve sondan yarım pay, arada `…` (zararsız dolgunun arkasına
    saklanan saldırı da yargıca ulaşır; toplam aynı, ek çağrı yok). Kural katmanı zaten bütün metne bakar."""
    if len(text) <= limit:
        return text
    head = (limit - 1) // 2
    return f"{text[:head]}…{text[len(text) - (limit - 1 - head):]}"


def judge_windows(text: str) -> tuple[str, ...]:
    """Metnin tamamı, yargıç sınırındaki örtüşen pencerelerle (kalıcı metnin kaydı, `JudgeScope.FULL`). Sınıra sığan
    metin tek pencere; son pencere metnin sonuna yaslanır. 20.000 karakter = 4 pencere."""
    last = len(text) - JUDGE_MAX_CHARS
    if last <= 0:
        return (text,)
    starts = [*range(0, last, JUDGE_MAX_CHARS - JUDGE_OVERLAP_CHARS), last]
    return tuple(text[s:s + JUDGE_MAX_CHARS] for s in starts)
