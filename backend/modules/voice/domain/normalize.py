"""Türkçe metin düzeltme (ADR-088 eki: kendi kodumuz): seslendirmeden önce rakam, tutar, tarih, saat, yüzde, telefon,
IP ve harf harf okunan kısaltma (büyük harf, boşluklu: "E F T") okunuşa çevrilir; değişen her parça (`changes`)
okunuş önizlemesinde işaretlenir.

Tek düzenli ifade, öncelik sırasıyla seçenekler: aynı yerde önce gelen kazanır (IP ondalıktan, tarih sayıdan önce).
Kesme işaretli ek okunuşa bitişir ve okunuşun son kelimesine uyar: "3'te" → "üçte", "09:30'da" → "dokuz otuzda",
"KVKK'ya" → "K V K K'ye", "15 TL'yi" → "on beş lirayı".

Sözlük en önce gelir: kurum sözlüğü (S3) "Maxi" → "maksi", "TL" → "Türk lirası" genel kuralın yerine geçer; tam
kelime, büyük / küçük harf duyarsız (kayıt istemezse), ek okunuşa uyar ("Maxi'ye" → "maksiye"). Merkezi sözlük
(ADR-088 ek) aynı aşamada, kurumun aynı yazılıştaki kaydı yoksa; değişikliği kurum için "kural"dır (merkezi liste
kuruma gösterilmez). Merkezi kök kaydı çekimli biçimi de yakalar: "rica" → "ricası".
"""
from __future__ import annotations

import re
from collections.abc import Sequence
from functools import lru_cache

from modules.voice.contract import Change, LexiconEntry, LexiconKind, Normalized
from modules.voice.domain.lexicon import CentralTerm
from modules.voice.domain.numbers_tr import cardinal, digits, number_text, ordinal

MONTHS = ("Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık")
CURRENCIES = {"TL": ("lira", "kuruş"), "₺": ("lira", "kuruş"), "lira": ("lira", "kuruş"),
              "USD": ("dolar", "sent"), "$": ("dolar", "sent"), "EUR": ("avro", "sent"), "€": ("avro", "sent")}
LETTERS = {"A": "a", "B": "be", "C": "ce", "Ç": "çe", "D": "de", "E": "e", "F": "fe", "G": "ge", "Ğ": "yumuşak ge",
           "H": "he", "I": "ı", "İ": "i", "J": "je", "K": "ke", "L": "le", "M": "me", "N": "ne", "O": "o", "Ö": "ö",
           "P": "pe", "Q": "kü", "R": "re", "S": "se", "Ş": "şe", "T": "te", "U": "u", "Ü": "ü", "V": "ve",
           "W": "çift ve", "X": "iks", "Y": "ye", "Z": "ze"}
VOWELS = set("AEIİOÖUÜ")
SPELLED_MAX = 3                         # bundan uzun, ünlülü kısaltma kelime gibi okunur
DAYS_MAX = 31
READINGS = {"IP": "ay pi"}             # harf harf okunmayan yaygın kısaltmalar (genel; kuruma özgüsü sözlükte, S3)

_L = "a-zçğıöşüâîû"                    # küçük harf (ek ve sıra sayısından sonraki kelime)
_W = "0-9A-Za-zÇĞİÖŞÜçğıöşüâîû"        # kelime karakteri (Türkçe harfler dahil)
_NUM = r"\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:,\d+)?"
_SUFFIX = rf"(?:['’](?P<suffix>[{_L}]+))?"
_RULES = (
    rf"(?P<ip>(?<![\d.])\d{{1,3}}(?:\.\d{{1,3}}){{3}}(?![\d.]))"
    rf"|(?P<phone>(?<![\d+])(?:\+90 ?|0)?5\d{{2}}[ -]?\d{{3}}[ -]?\d{{2}}[ -]?\d{{2}}(?!\d))"
    rf"|(?P<iso>(?<!\d)\d{{4}}-\d{{2}}-\d{{2}}(?!\d))"
    rf"|(?P<dmy>(?<![\d.])\d{{1,2}}[./]\d{{1,2}}[./]\d{{4}}(?!\d))"
    rf"|(?P<cur_pre>(?:₺|\$|€) ?(?:{_NUM}))"
    rf"|(?P<cur_post>(?:{_NUM}) ?(?:TL|₺|USD|EUR|\$|€|lira)(?![{_W}]))"
    rf"|(?P<pct>%\s?(?:{_NUM})|(?:{_NUM}) ?%)"
    rf"|(?P<time>(?<![\d.:,])(?:[01]?\d|2[0-3])[:.][0-5]\d(?![\d.:,]))"
    rf"|(?P<ord>(?<![\d.,])\d{{1,4}}\.(?=\s+[{_L}]))"
    rf"|(?P<num>(?<![{_W}.,])(?:{_NUM})(?![\d]))"
    rf"|(?P<abbr>(?<![{_W}])[A-ZÇĞİÖŞÜ]{{2,5}}(?![{_W}]))"
)


_RULE_PATTERN = re.compile(rf"(?:{_RULES})" + _SUFFIX)


@lru_cache(maxsize=256)
def _lexicon_pattern(terms: tuple[tuple[str, bool, bool], ...]) -> re.Pattern[str]:
    """Sözlük terimleri uzundan kısaya, her biri kendi harf duyarlılığıyla (kökse ardından gelen harflerle); kurum
    başına önbellekte."""
    def alt(term: str, *, exact: bool, stem: bool) -> str:
        body = re.escape(term) + (f"[{_L}]*" if stem else "")
        return body if exact else f"(?i:{body})"
    alts = "|".join(alt(term, exact=exact, stem=stem) for term, exact, stem in sorted(terms, key=lambda x: -len(x[0])))
    return re.compile(rf"(?<![{_W}])(?P<lex>{alts})(?![{_W}])" + _SUFFIX)


def normalize(text: str, lexicon: Sequence[LexiconEntry] = (), central: Sequence[CentralTerm] = ()) -> Normalized:
    """`lexicon`: kurumun telaffuz kayıtları (yalnızca tts türü), `central`: merkezi sözlük. İki aşama: önce sözlük
    terimleri yerine konur, genel kurallar yalnızca aradaki metinde çalışır — "15 TL" ve sözlükte "TL → Türk lirası"
    → "on beş Türk lirası". Kurumun kaydı aynı yazılıştaki merkezi kaydı ezer (harf duyarlılığından bağımsız)."""
    own = [CentralTerm(e.term, e.reading, e.case_sensitive) for e in lexicon if e.kind == LexiconKind.TTS and e.reading]
    mine = {t.term.casefold() for t in own}
    shared = [t for t in central if t.term.casefold() not in mine]
    terms = [(t, "lexicon") for t in own] + [(t, "rule") for t in shared]
    fixed: list[Change] = []
    if terms:
        pattern = _lexicon_pattern(tuple(sorted({(t.term, t.case_sensitive, t.stem) for t, _ in terms})))
        for m in pattern.finditer(text):
            hit = _lookup(m.group("lex"), terms)
            if hit:
                fixed.append(_change(m, _keep_stop(text, m, hit[0]), hit[1]))
    changes: list[Change] = []
    out: list[str] = []
    cursor = 0
    for f in [*fixed, None]:
        end = f.start if f else len(text)
        for m in _RULE_PATTERN.finditer(text, cursor, end):
            kind = next(k for k, v in m.groupdict().items() if v is not None and k != "suffix")
            spoken = _speak(kind, m.group(kind))
            if spoken is not None:
                change = _change(m, spoken, "rule")
                out.append(text[cursor:change.start] + change.spoken)
                changes.append(change)
                cursor = change.end
        out.append(text[cursor:end])
        if f:
            out.append(f.spoken)
            changes.append(f)
            cursor = f.end
    return Normalized(text, "".join(out), tuple(changes))


def _keep_stop(text: str, m: re.Match[str], spoken: str) -> str:
    """Noktalı kısaltma cümle sonundaysa nokta okunuşta kalır ("elma vb." → "elma ve benzeri."): durak, modelin
    tonlaması için gerekli. Metin ya da satır bitiyorsa her zaman; ardından büyük harf geliyorsa yalnızca küçük harfle
    başlayan kısaltmada ("vb. Sonra"), unvan ve adres değil ("Dr. Ayşe", "Mah. Cad.")."""
    lex = m.group("lex")
    if m.group("suffix") or not lex.endswith("."):
        return spoken
    rest = text[m.end():].lstrip(" \t")
    end = not rest or rest[0] == "\n" or (rest[0].isupper() and lex[0].islower())
    return spoken + "." if end else spoken


def _lookup(word: str, terms: list[tuple[CentralTerm, str]]) -> tuple[str, str] | None:
    """Eşleşen kelimenin okunuşu ve kaynağı: önce tam yazılış (kurum önce), yoksa en uzun kök + kalan harfler."""
    folded = word.casefold()
    for t, source in terms:
        if (word == t.term) if t.case_sensitive else (folded == t.term.casefold()):
            return t.reading, source
    stems = [(t, s) for t, s in terms if t.stem and (word.startswith(t.term) if t.case_sensitive
                                                     else folded.startswith(t.term.casefold()))]
    if not stems:
        return None
    t, source = max(stems, key=lambda x: len(x[0].term))
    return t.reading + word[len(t.term):], source


def _change(m: re.Match[str], spoken: str, source: str) -> Change:
    if m.group("suffix"):
        last = spoken.split()[-1]
        if last in LETTERS:             # harf harf okunuş: ek harfin adına uyar, kesmeyle ayrı ("K V K K'ye")
            spoken += "'" + harmonize(LETTERS[last], m.group("suffix"))
        else:
            spoken += harmonize(last, m.group("suffix"))
    return Change(m.start(), m.end(), m.group(0), spoken, source)


def _speak(kind: str, raw: str) -> str | None:  # noqa: C901 izin (ADR-094): tek geçişli tarayıcı
    """None: dokunma (ör. okunabilen kısaltma, geçersiz tarih)."""
    match kind:
        case "ip":
            return " nokta ".join(cardinal(int(p)) for p in raw.split("."))
        case "phone":
            return _phone(raw)
        case "iso":
            year, month, day = raw.split("-")
            return _date(day, month, year)
        case "dmy":
            day, month, year = re.split(r"[./]", raw)
            return _date(day, month, year)
        case "cur_pre" | "cur_post":
            return _money(raw)
        case "pct":
            return "yüzde " + number_text(raw.replace("%", "").strip())
        case "time":
            hour, minute = re.split(r"[:.]", raw)
            return cardinal(int(hour)) + ("" if minute == "00" else " " + _minute(minute))
        case "ord":
            return ordinal(int(raw[:-1]))
        case "num":
            return number_text(raw)
        case "abbr":
            if raw in READINGS:
                return READINGS[raw]
            if len(raw) > SPELLED_MAX and VOWELS & set(raw):
                return None             # NATO, TÜBİTAK: kelime gibi okunur
            return " ".join(raw)        # büyük harf, boşluklu: model harfi kendisi doğru okur ("E F T")
        case _:
            return None


def _date(day: str, month: str, year: str) -> str | None:
    d, m = int(day), int(month)
    if not (1 <= m <= len(MONTHS) and 1 <= d <= DAYS_MAX):
        return None
    return f"{cardinal(d)} {MONTHS[m - 1]} {cardinal(int(year))}"


def _minute(minute: str) -> str:
    return cardinal(int(minute)) if minute[0] != "0" else f"sıfır {cardinal(int(minute))}"


def _money(raw: str) -> str:
    unit = next(u for u in sorted(CURRENCIES, key=len, reverse=True) if u in raw)
    major, minor = CURRENCIES[unit]
    whole, _, cents = raw.replace(unit, "").strip().partition(",")
    spoken = f"{cardinal(int(whole.replace('.', '')))} {major}"
    if cents.strip("0"):
        spoken += f" {cardinal(int(cents.ljust(2, '0')[:2]))} {minor}"
    return spoken


def _phone(raw: str) -> str:
    """Türkiye cep numarası gruplarla: 0532 123 45 67 → "sıfır beş yüz otuz iki, yüz yirmi üç, kırk beş, altmış
    yedi"."""
    number = re.sub(r"\D", "", raw)
    prefix = ""
    if number.startswith("90"):
        prefix, number = "artı doksan, ", number[2:]
    lead = "sıfır " if number.startswith("0") else ""
    number = number.lstrip("0")
    groups = (number[:3], number[3:6], number[6:8], number[8:10])
    return prefix + lead + ", ".join(_group(g) for g in groups)


def _group(group: str) -> str:
    return digits(group) if group.startswith("0") else cardinal(int(group))


_BACK, _ROUND, _HARD = set("aıou"), set("ouöü"), set("fstkçşhp")
_PLAIN = str.maketrans("âîû", "aiu")
_FOUR = {(True, False): "ı", (True, True): "u", (False, False): "i", (False, True): "ü"}


def harmonize(word: str, suffix: str) -> str:
    """Eki okunuşun son kelimesine uydurur (ünlü uyumu, kaynaştırma ünsüzü, d/t ve c/ç sertleşmesi). Yazarın eki
    rakamın ya da kısaltmanın kendi kafasındaki okunuşuna göre yazılmıştır; okunuş değişince ek de değişir."""
    word = word.lower().translate(_PLAIN)           # şapkalı ünlü uyumda düzü gibi: "ricâ'ya" → "ricâya"
    vowels = [c for c in word if c in "aeıioöuü"]
    last = vowels[-1] if vowels else "e"
    ends_vowel = word[-1].lower() in "aeıioöuü"
    out: list[str] = []
    prev_hard = word[-1].lower() in _HARD
    for i, c in enumerate(suffix):
        if i == 0 and c in "yn" and not ends_vowel and len(suffix) > 1 and suffix[1] in "aeıiuü":
            continue                    # kaynaştırma ünsüzü yalnızca ünlüden sonra: kuruş+(y)u
        if i == 0 and c in "dt":
            c = "t" if prev_hard else "d"
        elif i == 0 and c in "cç":
            c = "ç" if prev_hard else "c"
        if c in "ae":
            c = "a" if last in _BACK else "e"
        elif c in "ıiuü":
            c = _FOUR[(last in _BACK, last in _ROUND)]
        if c in "aeıioöuü":
            last = c
        out.append(c)
    return "".join(out)
