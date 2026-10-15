"""Türkçe cümle bölme (kural tabanlı; docs/06 › Parçalama). Zemberek gibi bir dil kütüphanesi yerine:
yalnızca cümle sınırı gerekiyor, kısaltma listesi ve birkaç kuralla yeterli (JVM servisi gerekmez).

Nokta cümle sonu değildir:
- kısaltmadan sonra ("md.", "vb.", "No.", "Dr.", "R.G.", "A.Ş.")
- sıra sayısında ("13. Dairesi", "4. madde") ve ondalık/tarihte ("3.5", "05.04.2021")
- tek harfli baş harfte ("A. Yılmaz")
Cümle, noktalama + boşluk + büyük harf / rakam / tırnak / parantezle başlayan kelimeden bölünür.
"""
from __future__ import annotations

import re

# küçük harfle, noktasız; "r.g" gibi içi noktalılar da (nokta hariç son parça karşılaştırılır)
ABBREVIATIONS = frozenset([
    "md", "mad", "maddesi", "no", "nr", "vb", "vs", "vd", "bkz", "örn", "krş", "s", "sf", "ss", "sy", "c", "cilt", "yy",
    "bl", "böl", "fık", "bnt", "dr", "prof", "doç", "yrd", "av", "uzm", "müh", "mim", "ecz", "öğr", "gör", "arş", "hz",
    "sn", "sayın", "ltd", "şti", "a.ş", "aş", "a.o", "t.c", "tc", "r.g", "rg", "k.h.k", "khk", "t.b.m.m", "tbmm", "ykk",
    "yk", "mah", "cad", "sk", "sok", "apt", "bul", "kat", "d", "blok", "tel", "faks", "fax", "gsm", "gr", "kg", "mg",
    "km", "cm", "mm", "mt", "m", "lt", "ml", "ha", "dk", "sa", "oca", "şub", "mar", "nis", "may", "haz", "tem", "ağu",
    "eyl", "eki", "kas", "ara", "ing", "fr", "alm", "lat", "ar",
])

_CANDIDATE = re.compile(r"([.!?…]+['’”\")\]]*)(\s+)(?=[\"“'‘(\[A-ZÇĞİÖŞÜ0-9])")
_WORD_BEFORE = re.compile(r"([\wÇĞİÖŞÜçğıöşü.]+)$")


def split_sentences(text: str) -> list[str]:
    sentences: list[str] = []
    start = 0
    for m in _CANDIDATE.finditer(text):
        end = m.end(1)
        if m.group(1).startswith(".") and not _is_sentence_end(text[start:m.start(1)]):
            continue
        sentence = text[start:end].strip()
        if sentence:
            sentences.append(sentence)
        start = m.end(2)
    rest = text[start:].strip()
    if rest:
        sentences.append(rest)
    return sentences


def _is_sentence_end(before: str) -> bool:
    """Noktadan önceki kelimeye bakar: kısaltma, sıra sayısı ya da baş harf ise cümle bitmemiştir."""
    m = _WORD_BEFORE.search(before)
    if not m:
        return True
    word = m.group(1)
    bare = word.rstrip(".").casefold().replace("i̇", "i")
    if bare.isdigit():
        return False                                   # "13. Dairesi", "4. madde"
    if len(bare) == 1 and bare.isalpha():
        return False                                   # baş harf: "A. Yılmaz"
    last = bare.rsplit(".", 1)[-1] if "." in bare else bare
    return bare not in ABBREVIATIONS and last not in ABBREVIATIONS
