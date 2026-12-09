"""Akışta cümle cümle denetim (KS, T5): LiteLLM `incremental_diff` her turda birikmiş metni gönderir; servis son
tamamlanmış cümleye kadarını denetler, kalan kuyruğun uzunluğunu `stream_holdback_chars` olarak döner.

- Cümle sonu: `[.!?…]` + boşluk ya da metin sonu, satır sonu; kuyruk `SEGMENT_MAX_CHARS`'a ulaşınca orada kesilir.
- Dönen metin, istemciye gönderilmiş önekin ileri uzantısı olmalı (LiteLLM `stream_transform_underflow`).
- Noktalamasız biten son parça bekletilir; LiteLLM son turda onu bekletmeden gönderir ve servise "son" demez (risk 4):
  kural katmanı bütün metne uygulandığı için o parçayı da denetler, anlam katmanı denetleyemez.
"""
from __future__ import annotations

import hashlib
import re

SEGMENT_MAX_CHARS = 400          # ürün sabiti (docs/05): noktalamasız uzun kuyruk bundan sonra bölünür
JUDGE_CONTEXT_CHARS = 300        # yargıca yeni cümleyle giden önceki bağlam
JUDGE_MAX_CHARS = 6000           # yargıca giden metnin üst sınırı

_END = re.compile(r"[.!?…](?=\s|$)|\n")


def complete_length(text: str) -> int:
    """Tamamlanmış cümlelerin bittiği yer (sonrasındaki boşluk dahil); kuyruk `SEGMENT_MAX_CHARS`'ı aşarsa o kadarı
    da tamamlanmış sayılır."""
    end = 0
    for m in _END.finditer(text):
        end = m.end()
    while end < len(text) and text[end].isspace():
        end += 1
    while len(text) - end >= SEGMENT_MAX_CHARS:
        end += SEGMENT_MAX_CHARS
    return end


def holdback(text: str) -> int:
    """Bir sonraki tura bekletilecek kuyruk (`stream_holdback_chars`)."""
    return len(text) - complete_length(text)


def new_sentences(text: str, judged: int) -> str:
    """`judged` uzaklığından sonra yeni tamamlanan kısım (yargıca gidecek metin; boşsa yeni cümle yok)."""
    return text[judged:complete_length(text)].strip() if complete_length(text) > judged else ""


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
