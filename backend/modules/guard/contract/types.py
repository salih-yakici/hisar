"""guard sözleşmesinin değer kümeleri ve kural biçimi (KS, ADR-104). Değerler İngilizce (göç 0108 kuralı); saklanan
biçim `guard_profiles.policy` / `guard_floors.rules` jsonb'si (göç 0115, docs/02).

- Kategori ve konu eylemi: kapalı < işaretle < engelle (`RuleAction`).
- KVKK varlığı ve özel kural eylemi: maskele < engelle (`EntityAction`; bellekte bugünkü `Action` "MASK" / "BLOCK").
- Kip: izle (yalnızca sayılır, taban yine uygulanır) / uygula.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from uuid import UUID

from modules.guard.contract.rules import CustomRule, EntityRule


class Category(StrEnum):
    """Anlamsal kategoriler (ADR-025 tablosu + cinsel)."""
    PROMPT_ATTACK = "prompt_attack"
    INSULT = "insult"
    HATE = "hate"
    THREAT = "threat"
    SELF_HARM = "self_harm"
    SEXUAL = "sexual"
    SPECIAL_CATEGORY = "special_category"


class RuleAction(StrEnum):
    OFF = "off"
    FLAG = "flag"
    BLOCK = "block"


class EntityAction(StrEnum):
    MASK = "mask"
    BLOCK = "block"


class Mode(StrEnum):
    MONITOR = "monitor"
    ENFORCE = "enforce"


class Side(StrEnum):
    INPUT = "input"
    OUTPUT = "output"


class Outcome(StrEnum):
    PASSED = "passed"
    FLAGGED = "flagged"
    MASKED = "masked"
    BLOCKED = "blocked"
    WOULD_MASK = "would_mask"          # izle kipinde: uygulansaydı maskelenirdi
    WOULD_BLOCK = "would_block"        # izle kipinde: uygulansaydı engellenirdi
    UNCHECKED = "unchecked"            # yargıç erişilemedi / zaman aşımı / bütçe: istek geçti


class Source(StrEnum):
    """Denetimin kaynağı (Etkinlik kırılımı). `try` (Dene) sayılmaz."""
    GATEWAY = "gateway"
    API = "api"
    TRY = "try"


class FindingKind(StrEnum):
    CATEGORY = "category"
    ENTITY = "entity"
    CUSTOM = "custom"
    TOPIC = "topic"


class Verdict(StrEnum):
    """Denetimin uygulanan sonucu (dış API `action`)."""
    ALLOW = "allow"
    FLAG = "flag"
    MASK = "mask"
    BLOCK = "block"


@dataclass(frozen=True)
class Topic:
    """Yasak konu: kurumun doğal dille yazdığı tanım; yargıç `id` ile döner. Metin loglanmaz, sayılmaz."""
    id: str
    label: str
    description: str
    sides: frozenset[Side]
    action: RuleAction


def _no_categories() -> dict[Category, RuleAction]:
    return {}


def _no_entities() -> dict[str, EntityRule]:
    return {}


@dataclass(frozen=True)
class Rules:
    """Profilin ve tabanın kural biçimi. Eksik kategori `off`."""
    input: Mapping[Category, RuleAction] = field(default_factory=_no_categories)
    output: Mapping[Category, RuleAction] = field(default_factory=_no_categories)
    entities: Mapping[str, EntityRule] = field(default_factory=_no_entities)
    custom: tuple[CustomRule, ...] = ()
    topics: tuple[Topic, ...] = ()
    scan_output: bool = False          # model cevabında da kural katmanı
    scan_documents: bool = True        # araç sonuçlarında (doküman parçaları) da kural katmanı

    def categories(self, side: Side) -> Mapping[Category, RuleAction]:
        return self.input if side == Side.INPUT else self.output

    def category(self, side: Side, category: Category) -> RuleAction:
        return self.categories(side).get(category, RuleAction.OFF)


@dataclass(frozen=True)
class Policy:
    """Profil: kurallar, kip ve ret cümlesi (dış API ve Dene'de döner)."""
    rules: Rules
    mode: Mode = Mode.MONITOR
    refusal: str | None = None


@dataclass(frozen=True)
class ProfileRef:
    """Denetlenecek profil: `None` kurum varsayılanı; aksi hâlde profil kimliği ya da adı."""
    value: str | None = None


@dataclass(frozen=True)
class Finding:
    """Etkinliğe giden bulgu: yalnızca etiket (kategori, varlık etiketi, özel kural etiketi, konu kimliği)."""
    kind: FindingKind
    label: str
    side: Side
    outcome: Outcome
    count: int = 1


@dataclass(frozen=True)
class CheckResult:
    """Bir metnin denetimi. `text`: uygulanan maskeyle (engelde değişmeden). `blocked_by`: geçit etiketi
    (`Content blocked: <etiket>`). `unchecked`: anlam katmanı yapılamadı, istek geçti (K3)."""
    verdict: Verdict
    mode: Mode
    text: str
    blocked_by: str | None
    findings: tuple[Finding, ...]
    unchecked: bool = False
    refusal: str | None = None
    profile_id: UUID | None = None
