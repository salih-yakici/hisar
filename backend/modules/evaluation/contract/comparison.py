"""İki koşunun karşılaştırması (IAK, ADR-024 eki 1): sözleşme tipleri. Kural `domain/comparison.py`'de."""
from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Criterion(StrEnum):
    CHECKS = "checks"             # kesin kontroller: ifade, kaynak, araç, davranış, sınır; yargıç yok
    OVERALL = "overall"           # genel puan (`passed`); yargıca dayanır
    DURATION = "duration"
    TOKENS = "tokens"


class Decision(StrEnum):
    """Yeni kolun eskiye göre durumu; süre ve tokenda az olan iyidir."""
    BETTER = "better"
    WORSE = "worse"
    UNCLEAR = "unclear"           # fark şanstan ayrılamıyor
    TOO_SMALL = "too_small"       # fark sürekli ama en az değişimin altında
    NOT_DECIDED = "not_decided"   # karar verilmedi; nedeni `UndecidedReason`


class UndecidedReason(StrEnum):
    SAME_SETTINGS = "same_settings"
    JUDGE_UNVERIFIED = "judge_unverified"
    DIFFERENT_TIMES = "different_times"
    TOO_MANY_ERRORS = "too_many_errors"
    TOO_FEW_QUESTIONS = "too_few_questions"


@dataclass(frozen=True)
class CriterionResult:
    """`base` / `other`: puanda 0–1 oran, sürede ms, tokenda adet; hesaba giren soru yoksa None."""
    criterion: Criterion
    decision: Decision
    reason: UndecidedReason | None        # yalnızca `not_decided`
    questions: int                        # bu ölçüte giren soru sayısı
    base: float | None
    other: float | None
    base_higher: int                      # değeri eski kolda büyük olan soru sayısı
    other_higher: int
    equal: int


@dataclass(frozen=True)
class ExcludedQuestions:
    changed: int                          # beklentisi ya da kayıtlı yanıtı iki koşu arasında değişti
    only_base: int
    only_other: int
    no_answer: int                        # iki kolda da cevap alınan ortak denemesi yok


@dataclass(frozen=True)
class PassCount:
    """Ortak denemelerde geçen sayısı; payda iki kolda aynıdır."""
    base: int
    other: int
    trials: int


@dataclass(frozen=True)
class QuestionComparison:
    position: int                         # yeni kolun koşusundaki sıra (`CaseResult.position`)
    question: str
    checks: PassCount | None              # soruda kesin kontrol yok
    overall: PassCount | None             # yargıcın cevap verdiği ortak deneme yok


@dataclass(frozen=True)
class Comparison:
    same_settings: bool
    side_by_side: bool                    # iki kol birlikte koştu; süreye yalnızca o zaman karar verilir
    repeats: int                          # kullanılan ortak tekrar
    repeats_differ: bool
    min_questions: int                    # bir ölçütte karar için gereken en az soru
    unanswered_base: int                  # eşleşen sorularda cevap alınamayan deneme
    unanswered_other: int
    excluded: ExcludedQuestions
    criteria: tuple[CriterionResult, ...]
    questions: tuple[QuestionComparison, ...]
    # Yan yana koşuda değişen ayarların adı (studio `changed_fields`); boş: fark yok. None: gösterilmez — ayrı koşular,
    # tanımı görmeye yetmeyen kademe ya da okunamayan tanım
    changed_settings: list[str] | None = None


@dataclass(frozen=True)
class EvalEstimate:
    """Yan yana koşunun tahmini, iki kol birlikte. Asistanın biten koşusu yoksa süre ve token None."""
    questions: int
    duration_ms: int | None
    tokens: int | None                    # yargıcın harcadığı dahil değil
    runs_left: int                        # kurumun günlük hakkından kalan; karşılaştırma 2 harcar
