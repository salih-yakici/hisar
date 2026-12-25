"""Yargıç kalibrasyonunun uyum ölçüleri (OS adım 1; saf, yeni bağımlılık yok). Kullananlar: çok adımlı iş seti
(`planning/`, alt hedef başına karşılandı / karşılanmadı) ve sunum seti (`presentation/`, boyut başına 1–5).
Çok adımlı iş setinin cevap kimliği ve kalibrasyon dosyaları da burada (`answer_id`, `calibration_files`).

Puan birleştirme kuralları (OS tasarım kaydı teslim notu 2; rapor başlığına `RULES` yazılır):
- **İkili puan (set 1):** iki puanlayıcının ayrıştığı her alt hedef uzlaşmayla tek değere bağlanır
  (`consensus_binary`); uzlaşma kaydı olmayan ayrışma hatadır. İnsanlar arası uyum (Cohen kappa) uzlaşmadan önceki
  puanlarla, yargıç–insan uyumu uzlaşılmış değerle hesaplanır. "İki puanın ortalaması" ikili puanda kullanılmaz.
- **1–5 puan (set 3):** iki puanlayıcının 2 ya da daha çok ayrıştığı öğe uzlaşmayla yeniden puanlanır
  (`needs_consensus`); uzlaşmadan sonra ortalama ,5 olabilir. Kuadratik ağırlıklı kappa yalnızca tam sayı kategoride
  hesaplanır: yargıç her puanlayıcının (uzlaşmadan sonraki) puanıyla ayrı kıyaslanır ve düşük olan alınır
  (`judge_kappa`); yuvarlama yok. ±1 içinde uyum (ortalama puan için ek satır) ortalamayla hesaplanır.
- **Tanımsız kappa** (beklenen uyum 1: iki taraf da hep aynı tek değeri verdi) `None` döner; `None` eşiği geçmez,
  o boyut kapı olmaz, bilgi satırı olur.
- **Ayar / sınama bölmesi:** sabit tohumla, öğe kimliğinin özetine göre sıralanır; ilk %40 ayar (`tune`), kalanı
  sınama (`test`). Aynı tohum ve kimliklerle her koşuda aynı bölme; kapı kararı yalnızca sınama etiketleriyle.
"""
from __future__ import annotations

import hashlib
import math
from collections import Counter
from collections.abc import Hashable, Mapping, Sequence

RULES = ("ikili puan: ayrışan alt hedef uzlaşmayla tek değer; insanlar arası kappa uzlaşmadan önce, yargıç–insan "
         "uzlaşılmış değerle · 1–5 puan: ≥2 ayrışma uzlaşmayla yeniden puanlanır; yargıç her puanlayıcıyla ayrı "
         "kuadratik kappa, düşük olan; yuvarlama yok · tanımsız kappa kapı değil")
TUNE, TEST = "tune", "test"
TUNE_SHARE = 0.4
CONSENSUS_GAP = 2           # 1–5 puanda bu kadar ya da daha çok ayrışma uzlaşmayla yeniden puanlanır


def _pairs(a: Sequence, b: Sequence) -> None:
    if len(a) != len(b) or not a:
        raise ValueError("uyum için eşit uzunlukta, boş olmayan iki puan dizisi gerekir")


def cohen_kappa(a: Sequence[Hashable], b: Sequence[Hashable]) -> float | None:
    """Cohen kappa (adsal kategori). Tanımsızsa (beklenen uyum 1) None."""
    _pairs(a, b)
    n = len(a)
    observed = sum(x == y for x, y in zip(a, b, strict=True)) / n
    ca, cb = Counter(a), Counter(b)
    expected = sum(ca[k] * cb[k] for k in ca) / (n * n)
    if math.isclose(expected, 1.0):
        return None
    return (observed - expected) / (1 - expected)


def quadratic_kappa(a: Sequence[int], b: Sequence[int], low: int = 1, high: int = 5) -> float | None:
    """Kuadratik ağırlıklı kappa, `low`..`high` tam sayı kategorileriyle. Kesirli puan hatadır (yuvarlama yok).
    Tanımsızsa (beklenen uzaklık 0) None."""
    _pairs(a, b)
    for x in (*a, *b):
        if isinstance(x, bool) or not isinstance(x, int) or not low <= x <= high:
            raise ValueError(f"kuadratik kappa {low}..{high} tam sayı puan ister: {x!r}")
    n, span = len(a), (high - low) ** 2
    ca, cb = Counter(a), Counter(b)
    observed = sum((x - y) ** 2 for x, y in zip(a, b, strict=True)) / (n * span)
    expected = sum(ca[i] * cb[j] * (i - j) ** 2 for i in ca for j in cb) / (n * n * span)
    if math.isclose(expected, 0.0):
        return None
    return 1 - observed / expected


def within_one(a: Sequence[float], b: Sequence[float]) -> float:
    """İki puan dizisinde farkı ≤ 1 olan öğelerin oranı (ortalama puan için ek satır)."""
    _pairs(a, b)
    return sum(abs(x - y) <= 1 for x, y in zip(a, b, strict=True)) / len(a)


def needs_consensus(a: Sequence[int], b: Sequence[int], gap: int = CONSENSUS_GAP) -> list[int]:
    """1–5 puanda uzlaşmayla yeniden puanlanacak öğelerin sırası (fark ≥ `gap`)."""
    _pairs(a, b)
    return [i for i, (x, y) in enumerate(zip(a, b, strict=True)) if abs(x - y) >= gap]


def consensus_binary(a: Sequence[int], b: Sequence[int], resolved: Mapping[int, int]) -> list[int]:
    """İkili puanın uzlaşılmış değeri: aynıysa o, ayrışıyorsa `resolved[sıra]` (0 ya da 1). Uzlaşmasız ayrışma
    hatadır."""
    _pairs(a, b)
    out = []
    for i, (x, y) in enumerate(zip(a, b, strict=True)):
        if {x, y} - {0, 1}:
            raise ValueError(f"ikili puan 0 ya da 1 olmalı: {x!r}, {y!r}")
        if x == y:
            out.append(x)
        elif resolved.get(i) in (0, 1):
            out.append(resolved[i])
        else:
            raise ValueError(f"ayrışan öğenin uzlaşma değeri yok: sıra {i}")
    return out


def judge_kappa(judge: Sequence[int], raters: Sequence[Sequence[int]]) -> float | None:
    """1–5 puanda yargıç–insan uyumu: yargıç her puanlayıcıyla ayrı kuadratik kappa, düşük olan (biri tanımsızsa
    None). Ortalama alınmaz: ,5 kategorisi kappaya girmez."""
    if not raters:
        raise ValueError("en az bir puanlayıcı gerekir")
    values = [quadratic_kappa(judge, r) for r in raters]
    return None if any(v is None for v in values) else min(v for v in values if v is not None)


SAMPLE_RULE = "sabit tohumla seçim: cevap kimliği sha256(tohum:kimlik) sırasıyla ilk n (mod ve sonuçtan bağımsız)"


def _order(ids: Sequence[str], seed: int) -> list[str]:
    return sorted(ids, key=lambda i: hashlib.sha256(f"{seed}:{i}".encode()).hexdigest())


def sample(ids: Sequence[str], n: int, seed: int) -> list[str]:
    """Etiketlenecek cevapların / destelerin seçimi (`SAMPLE_RULE`): havuzdan sabit tohumla n öğe."""
    if len(set(ids)) != len(ids):
        raise ValueError("kimlik tekrar ediyor")
    return _order(ids, seed)[:n]


def stratified_sample(pool: Mapping[str, tuple[str, bool]], n: int, seed: int) -> list[str]:
    """Kimlik → (seviye, işaret) havuzundan n öğe: seviyeler sırayla, her seviyede işaretli ve işaretsiz dönüşümlü;
    biten hücrenin payı aynı seviyenin öbür hücresine geçer. Hücre içi sıra sabit tohumla (`_order`)."""
    cells: dict[str, dict[bool, list[str]]] = {level: {True: [], False: []} for level, _ in sorted(pool.values())}
    for i in _order(list(pool), seed):
        level, flagged = pool[i]
        cells[level][flagged].append(i)
    out: list[str] = []
    turn = 0
    while len(out) < n and any(c[True] or c[False] for c in cells.values()):
        for cell in cells.values():
            take = cell[turn % 2 == 0] or cell[turn % 2 == 1]
            if take and len(out) < n:
                out.append(take.pop(0))
        turn += 1
    return out


def stratified_split(strata: Mapping[str, tuple[str, bool]], seed: int,
                     tune_share: float = TUNE_SHARE) -> dict[str, str]:
    """Ayar / sınama bölmesi, katmanların içinde aynı payla: öğeler katman katman dizilir, pay boyunca eşit aralıkla
    ayar seçilir (toplam `floor(n × pay)`)."""
    order = sorted(_order(list(strata), seed), key=lambda i: strata[i])
    due = [math.floor(k * tune_share + 1e-9) for k in range(len(order) + 1)]
    return {i: TUNE if due[k + 1] > due[k] else TEST for k, i in enumerate(order)}


def wilson(hits: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Oranın %95 belirsizlik aralığı (Wilson)."""
    if n <= 0:
        raise ValueError("aralık için en az bir gözlem gerekir")
    p, spread = hits / n, z * z / n
    centre, half = p + spread / 2, z * math.sqrt(p * (1 - p) / n + spread / (4 * n))
    return (centre - half) / (1 + spread), (centre + half) / (1 + spread)


def observed(a: Sequence[Hashable], b: Sequence[Hashable]) -> float:
    """Gözlenen uyum (kappa paradoksuna karşı kappayla birlikte raporlanır)."""
    _pairs(a, b)
    return sum(x == y for x, y in zip(a, b, strict=True)) / len(a)


def split(ids: Sequence[str], seed: int, tune_share: float = TUNE_SHARE) -> dict[str, str]:
    """Sabit tohumla ayar / sınama bölmesi: kimlik özetine göre sıralanır, ilk `round(n × pay)` öğe ayar."""
    if len(set(ids)) != len(ids):
        raise ValueError("kimlik tekrar ediyor")
    order = _order(ids, seed)
    tune = set(order[: round(len(order) * tune_share)])
    return {i: TUNE if i in tune else TEST for i in ids}


def _passes(value: float | None, floor: float) -> bool:
    return value is not None and value >= floor


def gated(inter: Mapping[str, float | None], judge: Mapping[str, float | None], floor: float) -> list[str]:
    """Kapıya giren boyutlar: hem insanlar arası hem yargıç–insan uyumu eşiği geçen (None geçmez). Geri kalanı
    bilgi satırıdır."""
    return [d for d in inter if _passes(inter[d], floor) and _passes(judge.get(d), floor)]


def answer_id(run: str, item_id: str, rep: int) -> str:
    """Kalibrasyon cevap kimliği: mod taşımaz (puanlayan ve yargıç modu bilmez)."""
    return hashlib.sha256(f"{run}/{item_id}/{rep}".encode()).hexdigest()[:10]


def calibration_files(rows: list[dict]) -> tuple[dict[str, dict], dict[str, list[bool] | None]]:
    """Kalibrasyon için iki dosyanın içeriği, cevap kimliğine göre sıralı (satır sırası modu açık etmez):
    puanlayana giden cevaplar yalnızca görev ve cevap; yargıç kararları ayrı (puanlayan görmez)."""
    ordered = sorted(rows, key=lambda r: r["answer_id"])
    answers = {r["answer_id"]: {"task": r["id"], "answer": r["full_answer"]} for r in ordered}
    verdicts = {r["answer_id"]: r.get("goals") for r in ordered}
    return answers, verdicts
