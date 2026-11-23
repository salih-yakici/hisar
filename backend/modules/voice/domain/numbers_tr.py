"""Türkçe sayı okunuşu (ADR-088 eki: kendi kodumuz). TDK yazımıyla ayrı kelimeler: 1254 → "bin iki yüz elli dört".
"bir bin" / "bir yüz" denmez. Saf; seslendirme öncesi metin düzeltmenin (`normalize`) temeli."""
from __future__ import annotations

ONES = ("", "bir", "iki", "üç", "dört", "beş", "altı", "yedi", "sekiz", "dokuz")
TENS = ("", "on", "yirmi", "otuz", "kırk", "elli", "altmış", "yetmiş", "seksen", "doksan")
SCALES = ((10**12, "trilyon"), (10**9, "milyar"), (10**6, "milyon"), (10**3, "bin"))
MAX = 10**15 - 1

# Sıra sayısı son kelimeden: okunuşun son kelimesi bu kümeden biridir (ünlü uyumu ve "dört → dördüncü" ünsüz yumuşaması)
ORDINAL_LAST = {
    "sıfır": "sıfırıncı", "bir": "birinci", "iki": "ikinci", "üç": "üçüncü", "dört": "dördüncü", "beş": "beşinci",
    "altı": "altıncı", "yedi": "yedinci", "sekiz": "sekizinci", "dokuz": "dokuzuncu", "on": "onuncu",
    "yirmi": "yirminci", "otuz": "otuzuncu", "kırk": "kırkıncı", "elli": "ellinci", "altmış": "altmışıncı",
    "yetmiş": "yetmişinci", "seksen": "sekseninci", "doksan": "doksanıncı", "yüz": "yüzüncü", "bin": "bininci",
    "milyon": "milyonuncu", "milyar": "milyarıncı", "trilyon": "trilyonuncu",
}


def _below_thousand(n: int) -> list[str]:
    hundreds, rest = divmod(n, 100)
    words: list[str] = []
    if hundreds:
        words += ([] if hundreds == 1 else [ONES[hundreds]]) + ["yüz"]
    tens, ones = divmod(rest, 10)
    return words + [w for w in (TENS[tens], ONES[ones]) if w]


def cardinal(n: int) -> str:
    """Tam sayı → okunuş. Sınırın dışı (±10^15) rakam rakam okunur."""
    if n < 0:
        return "eksi " + cardinal(-n)
    if n == 0:
        return "sıfır"
    if n > MAX:
        return digits(str(n))
    words: list[str] = []
    for value, name in SCALES:
        count, n = divmod(n, value)
        if count:
            words += ([] if count == 1 and name == "bin" else _below_thousand(count)) + [name]
    return " ".join(words + _below_thousand(n))


def ordinal(n: int) -> str:
    words = cardinal(n).split()
    return " ".join(words[:-1] + [ORDINAL_LAST[words[-1]]])


def digits(text: str) -> str:
    """Rakam rakam (sıfır dahil): kod, numara."""
    return " ".join("sıfır" if c == "0" else ONES[int(c)] for c in text if c.isdigit())


def number_text(text: str) -> str:
    """Rakamla yazılmış sayı (binlik nokta, ondalık virgül) → okunuş: "1.254,15" → "bin iki yüz elli dört virgül on
    beş". Ondalık kısım baştaki sıfırlarla rakam rakam ("0,05" → "sıfır virgül sıfır beş")."""
    whole, _, fraction = text.partition(",")
    spoken = cardinal(int(whole.replace(".", "")))
    if not fraction:
        return spoken
    zeros = len(fraction) - len(fraction.lstrip("0"))
    tail = (["sıfır"] * zeros) + ([cardinal(int(fraction))] if fraction.strip("0") else [])
    return f"{spoken} virgül {' '.join(tail)}"
