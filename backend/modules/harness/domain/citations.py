"""Atıf onarımı (1.7 değerlendirmesinde bulundu): model [n] yerine "[İzin Yönetmeliği, Madde 4]" gibi
metin atıf yazabiliyor; portal yalnızca numaralı atıfları kaynağa bağlar, kullanıcı kaynak göremezdi.
Köşeli parantezdeki "Madde N" (ve varsa doküman adı) kaynak başlıklarıyla eşleşirse [n]'ye çevrilir."""
from __future__ import annotations

import re

from modules.harness.domain.agent import Source

_BRACKET = re.compile(r"\[([^\[\]\d][^\[\]]{0,120})\]")
_ARTICLE = re.compile(r"madde(?:ler)?\s*(\d+(?:\.\d+)*)", re.IGNORECASE)


_ASCII = str.maketrans("çğıöşüâîû", "cgiosuaiu")


def _fold(text: str) -> str:
    return text.replace("İ", "i").replace("I", "ı").lower()


def _words(text: str) -> set[str]:
    """Doküman adı karşılaştırması için: ASCII'ye katlanmış, 3+ harfli kelimeler (madde/sayı hariç)."""
    words = re.findall(r"[a-z]{3,}", _fold(text).translate(_ASCII))
    return {w for w in words if not w.startswith("madde")}


def _match(label: str, sources: list[Source]) -> list[int]:
    articles = _ARTICLE.findall(label)
    if not articles:
        return []
    out: list[int] = []
    for number in articles:
        candidates = [s for s in sources
                      if any(re.search(rf"\bmadde\s*{re.escape(number)}\b", _fold(h)) for h in s.heading_path)]
        # Birden çok dokümanda aynı madde no varsa etiketteki doküman adı kelimeleriyle en çok örtüşen
        label_words = _words(label)
        overlap = {c.n: len(label_words & _words(" ".join((c.filename.replace("-", " "), *c.heading_path[:-1]))))
                   for c in candidates}
        best = max(overlap.values(), default=0)
        narrowed = [c for c in candidates if best > 0 and overlap[c.n] == best]
        if len({c.document_id for c in narrowed}) > 1:
            narrowed = []
        chosen = narrowed or (candidates if len({c.document_id for c in candidates}) == 1 else [])
        out += [s.n for s in chosen[:1]]
    return list(dict.fromkeys(out))


def repair_citations(answer: str, sources: list[Source]) -> str:
    if not sources:
        return answer

    def replace(m: re.Match[str]) -> str:
        numbers = _match(m.group(1), sources)
        return "".join(f"[{n}]" for n in numbers) if numbers else m.group(0)

    return _BRACKET.sub(replace, answer)
