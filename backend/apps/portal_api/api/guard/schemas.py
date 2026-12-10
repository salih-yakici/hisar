"""Koruma sayfasının şemaları (KS adım 11, docs/03 › Koruma): profil, taban, Dene, etkinlik, durum. Kural biçimi
guard'ın saklanan biçimiyle aynı (`domain/policy.py`); değer kümeleri guard sözleşmesinin `StrEnum`'ları, küme dışı
değer 422. Kural değerleri yalnızca kurumun kendi yöneticisine döner; metin saklanmaz."""
from __future__ import annotations

from dataclasses import asdict
from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator

from apps.portal_api.api.schemas import OutModel
from modules.guard.contract import (
    Category,
    CheckResult,
    EntityAction,
    FindingKind,
    Mode,
    Outcome,
    Policy,
    RuleAction,
    Rules,
    Side,
    Source,
    Verdict,
)
from modules.guard.domain.policy import (
    NAME_MAX,
    REFUSAL_MAX,
    floor_from_json,
    policy_from_json,
    rules_from_json,
    rules_to_json,
)
from modules.guard.services.activity import ActivityCount
from modules.guard.services.floor import Floor
from modules.guard.services.profiles import Profile
from modules.guard.services.status import StatusView

CUSTOM_MAX = 200                # şema tavanı; asıl sınır kurum kısıtı (`guardrail_rules_per_tenant`, 409)
TOPICS_MAX = 50                 # şema tavanı; asıl sınır `guard_topics_per_profile` (409)
TEXT_MAX = 1_000_000            # şema tavanı; asıl sınır `guard_check_max_chars` (422)
INSTRUCTION_MAX = 1000          # şema tavanı; asıl sınır guard doğrulaması (10–500, boşluk sadeleşir)

# Kategori eylemi: `redirect` yalnızca konuda (KYR, ADR-104 Ek 6) — kategoride küme dışı, Pydantic 422
CategoryAction = Literal[RuleAction.OFF, RuleAction.FLAG, RuleAction.BLOCK]


class GuardEntityRuleIO(BaseModel):
    enabled: bool
    action: EntityAction


class GuardCustomRuleIO(BaseModel):
    kind: Literal["keyword", "pattern"]
    label: str = Field(max_length=100)
    value: str = Field(max_length=200)
    action: EntityAction


class GuardTopicIO(BaseModel):
    id: str = Field(max_length=40)
    label: str = Field(max_length=100)
    description: str = Field(max_length=1000)
    sides: list[Side] = Field(min_length=1, max_length=2)
    action: RuleAction
    instruction: str | None = Field(default=None, max_length=INSTRUCTION_MAX)   # yalnızca `redirect`te saklanır


class GuardRulesIO(BaseModel):
    input: dict[Category, CategoryAction] = Field(default_factory=dict[Category, CategoryAction])
    output: dict[Category, CategoryAction] = Field(default_factory=dict[Category, CategoryAction])
    entities: dict[str, GuardEntityRuleIO] = Field(default_factory=dict[str, GuardEntityRuleIO])
    custom: list[GuardCustomRuleIO] = Field(default_factory=list[GuardCustomRuleIO], max_length=CUSTOM_MAX)
    topics: list[GuardTopicIO] = Field(default_factory=list[GuardTopicIO], max_length=TOPICS_MAX)
    scan_output: bool = False
    scan_documents: bool | None = None           # yoksa profilde açık, tabanda kapalı

    def to_rules(self) -> Rules:
        return rules_from_json(self.model_dump(mode="json"))

    def to_floor(self) -> Rules:
        return floor_from_json(self.model_dump(mode="json"))

    @classmethod
    def of_rules(cls, rules: Rules) -> GuardRulesIO:
        return cls.model_validate(rules_to_json(rules))


class GuardPolicyIO(OutModel):
    mode: Mode = Mode.MONITOR
    refusal: str | None = Field(default=None, max_length=REFUSAL_MAX)                  # mesaj engelinde
    refusal_output: str | None = Field(default=None, max_length=REFUSAL_MAX)           # cevap engelinde; boşsa refusal
    rules: GuardRulesIO = Field(default_factory=GuardRulesIO)

    def to_policy(self) -> Policy:
        return policy_from_json(self.model_dump(mode="json"))

    @classmethod
    def of_policy(cls, p: Policy) -> GuardPolicyIO:
        return cls.of(p, rules=GuardRulesIO.of_rules(p.rules))


class GuardProfileIn(BaseModel):
    name: str = Field(min_length=1, max_length=NAME_MAX)
    policy: GuardPolicyIO


class GuardProfileOut(OutModel):
    id: UUID
    name: str
    is_default: bool
    policy: GuardPolicyIO
    created_at: datetime
    updated_at: datetime

    @classmethod
    def of_profile(cls, p: Profile) -> GuardProfileOut:
        return cls.of(p, policy=GuardPolicyIO.of_policy(p.policy))


class GuardFloorIn(BaseModel):
    rules: GuardRulesIO


class GuardFloorOut(OutModel):
    rules: GuardRulesIO
    updated_at: datetime | None

    @classmethod
    def of_floor(cls, f: Floor) -> GuardFloorOut:
        return cls.of(f, rules=GuardRulesIO.of_rules(f.rules))


class GuardProtectionIn(BaseModel):
    """Kurum anahtarı "Korumayı tamamen kapat" (KYR): `off: true` geçitte bütün korumayı kapatır."""
    off: bool


class GuardProtectionOut(BaseModel):
    off: bool


class GuardCheckIn(BaseModel):
    """Dene: kayıtlı profil (`profile_id`) ya da kaydedilmemiş taslak (`policy`); ikisi de yoksa kurum varsayılanı."""
    side: Side = Side.INPUT
    text: str = Field(min_length=1, max_length=TEXT_MAX)
    profile_id: UUID | None = None
    policy: GuardPolicyIO | None = None

    @model_validator(mode="after")
    def one_target(self) -> GuardCheckIn:
        if self.profile_id is not None and self.policy is not None:
            raise ValueError("profile_id ya da policy; ikisi birden verilemez")
        return self


class GuardFindingOut(OutModel):
    kind: FindingKind
    label: str
    side: Side
    outcome: Outcome
    count: int


class GuardCheckOut(OutModel):
    verdict: Verdict
    mode: Mode
    text: str                                    # uygulanan maskeyle (engelde değişmeden)
    blocked_by: str | None
    unchecked: bool
    refusal: str | None
    profile_id: UUID | None
    findings: list[GuardFindingOut]
    redirect: list[str] | None = None            # uygulanan yönlendirme konularının kimlikleri

    @classmethod
    def of_result(cls, r: CheckResult) -> GuardCheckOut:
        return cls.of(r, findings=[GuardFindingOut.of(f) for f in r.findings])


class GuardActivityRowOut(OutModel):
    day: date
    profile_id: UUID
    source: Source
    side: Side
    rule_kind: FindingKind
    rule: str                                    # yalnızca etiket (kategori, varlık, kural etiketi, konu kimliği)
    outcome: Outcome
    count: int

    @classmethod
    def of_count(cls, c: ActivityCount) -> GuardActivityRowOut:
        return cls.model_validate({**asdict(c.key), "count": c.count})        # hücre + sayaç


class GuardActivityOut(BaseModel):
    days: int
    rows: list[GuardActivityRowOut]


class GuardServiceStatusOut(OutModel):
    reachable: bool
    judge_model: str | None
    judge_healthy: bool
    judge_error_at: datetime | None
    judge_error_reason: str | None


class GuardPackEntityOut(OutModel):
    slug: str
    name: str
    label: str
    description: str
    default_enabled: bool
    default_action: EntityAction

    @field_validator("default_action", mode="before")
    @classmethod
    def _lower(cls, value: object) -> object:
        return value.lower() if isinstance(value, str) else value       # paket "MASK" / "BLOCK" yazar


class GuardStatusOut(OutModel):
    service: GuardServiceStatusOut
    floor_semantic: list[Category]
    categories: list[Category]
    pack_name: str
    pack_version: int
    entities: list[GuardPackEntityOut]
    limits: dict[str, int]
    protection_off: bool | None = None       # KYR: kurum korumayı tamamen kapattı (uyarı şeridi)

    @classmethod
    def of_view(cls, v: StatusView) -> GuardStatusOut:
        e = v.service.judge_error
        service = GuardServiceStatusOut.of(v.service, judge_error_at=e.at if e else None,
                                           judge_error_reason=e.reason if e else None)
        return cls.of(v, service=service, floor_semantic=sorted(v.floor_semantic), categories=list(Category),
                      pack_name=v.pack.name, pack_version=v.pack.version,
                      entities=[GuardPackEntityOut.of(x) for x in v.pack.entities],
                      limits={k.value: n for k, n in v.limits.items()})
