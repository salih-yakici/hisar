"""Profil + kurum tabanı → etkin kurallar (KS, T4). Kural başına:

- uygulanan = max(taban, profil uygula kipindeyse); izle kipinde yalnızca taban uygulanır;
- gözlenen = max(taban, profil) — izle kipinde "uygulansaydı" sayısı buradan;
- anlamsal anahtar kapalı asistanda (K1) profilin kategori ve konuları kapalı sayılır, tabanınkiler kalır;
- "Koruma kapalı" asistanda (KYR D, `enabled=False`) profil kuralları yok sayılır: uygulanan = gözlenen = taban.

Taban hiçbir profilde gevşetilemez: kategori ve konu kapalı < işaretle < yönlendir < engelle; varlık kapalı < maskele
< engelle; özel kurallar birleşir (aynı kural iki yerdeyse güçlü eylem). Aynı kimlikli konu taraf başına birleşir:
yönlendirme yalnızca girdide geçerli, talimat profilden (taban talimat taşımaz).
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace

from modules.guard.contract import (
    Action,
    Category,
    CustomRule,
    EntityRule,
    Mode,
    Pack,
    Policy,
    RuleAction,
    Rules,
    Side,
    Topic,
)

_RULE_ORDER = {RuleAction.OFF: 0, RuleAction.FLAG: 1, RuleAction.REDIRECT: 2, RuleAction.BLOCK: 3}
_ENTITY_ORDER: dict[Action, int] = {"MASK": 1, "BLOCK": 2}


@dataclass(frozen=True)
class Effective:
    applied: Rules
    observed: Rules
    mode: Mode
    refusal: str | None
    refusal_output: str | None = None

    def refusal_for(self, side: Side) -> str | None:
        """Engelde gösterilecek kurum metni: cevapta `refusal_output`, boşsa mesaj metni (K1)."""
        return (self.refusal_output or self.refusal) if side == Side.OUTPUT else self.refusal


def _stronger(a: RuleAction, b: RuleAction) -> RuleAction:
    return a if _RULE_ORDER[a] >= _RULE_ORDER[b] else b


def _categories(a: Mapping[Category, RuleAction], b: Mapping[Category, RuleAction]) -> dict[Category, RuleAction]:
    return {c: _stronger(a.get(c, RuleAction.OFF), b.get(c, RuleAction.OFF)) for c in {*a, *b}}


def _entity(a: EntityRule | None, b: EntityRule | None) -> EntityRule:
    on = [r for r in (a, b) if r is not None and r.enabled]
    if not on:
        return a or b or EntityRule(False, "MASK")
    return EntityRule(True, max((r.action for r in on), key=lambda x: _ENTITY_ORDER[x]))


def _custom(a: tuple[CustomRule, ...], b: tuple[CustomRule, ...]) -> tuple[CustomRule, ...]:
    merged: dict[tuple[str, str], CustomRule] = {}
    for rule in (*a, *b):
        key = (rule.kind, rule.value.casefold())
        old = merged.get(key)
        if old is None or _ENTITY_ORDER[rule.action] > _ENTITY_ORDER[old.action]:
            merged[key] = rule if old is None else replace(old, action=rule.action)
    return tuple(merged.values())


def _covering(topics: tuple[Topic, ...], topic_id: str, side: Side) -> Topic | None:
    return next((t for t in topics if t.id == topic_id and side in t.sides), None)


def _side_rule(floor: Topic | None, profile: Topic | None, side: Side) -> tuple[RuleAction, str | None] | None:
    """Bir taraf için (eylem, talimat): güçlü eylem; yönlendirme yalnızca girdide (çıktıda tabanın eylemi kalır);
    talimat yalnızca profilin yönlendirmesinden."""
    if profile is not None and profile.action == RuleAction.REDIRECT and side != Side.INPUT:
        profile = None
    if floor is None and profile is None:
        return None
    action = _stronger(floor.action if floor else RuleAction.OFF, profile.action if profile else RuleAction.OFF)
    return action, profile.instruction if profile and action == RuleAction.REDIRECT else None


def _topics(floor: tuple[Topic, ...], profile: tuple[Topic, ...]) -> tuple[Topic, ...]:
    """Aynı kimlikli konular taraf başına birleşir (ad ve tanım tabandan): iki tarafın eylemi ve talimatı aynıysa tek
    konu, farklıysa aynı kimlikte, taraf kümeleri ayrık iki konu (`_topic_action` / `targets` taraf süzgeciyle okur)."""
    named: dict[str, Topic] = {}
    for t in (*floor, *profile):
        named.setdefault(t.id, t)
    out: list[Topic] = []
    for base in named.values():
        parts: dict[tuple[RuleAction, str | None], frozenset[Side]] = {}
        for side in Side:
            rule = _side_rule(_covering(floor, base.id, side), _covering(profile, base.id, side), side)
            if rule is not None:
                parts[rule] = parts.get(rule, frozenset()) | {side}
        out += [replace(base, sides=sides, action=action, instruction=instruction)
                for (action, instruction), sides in parts.items()]
    return tuple(out)


def combine(floor: Rules, profile: Rules) -> Rules:
    return Rules(
        input=_categories(floor.input, profile.input),
        output=_categories(floor.output, profile.output),
        entities={s: _entity(floor.entities.get(s), profile.entities.get(s)) for s in {*floor.entities,
                                                                                      *profile.entities}},
        custom=_custom(floor.custom, profile.custom),
        topics=_topics(floor.topics, profile.topics),
        scan_output=floor.scan_output or profile.scan_output,
        scan_documents=floor.scan_documents or profile.scan_documents,
    )


def without_semantic(rules: Rules) -> Rules:
    return replace(rules, input={}, output={}, topics=())


def effective(policy: Policy, floor: Rules, *, semantic: bool, enabled: bool = True) -> Effective:
    """`enabled=False` ("Koruma kapalı" asistan): profil kuralları ve ret metni yok, kip ne olursa olsun taban
    uygulanır."""
    if not enabled:
        return Effective(floor, floor, policy.mode, None)
    profile = policy.rules if semantic else without_semantic(policy.rules)
    observed = combine(floor, profile)
    applied = observed if policy.mode == Mode.ENFORCE else floor
    return Effective(applied, observed, policy.mode, policy.refusal, policy.refusal_output)


def floor_semantic(floor: Rules) -> frozenset[Category]:
    """Tabanın girdi ya da çıktıda zorladığı anlamsal kategoriler (asistanda anahtar kilidi, K1)."""
    return frozenset(c for side in Side for c, a in floor.categories(side).items() if a != RuleAction.OFF)


def storage_rules(profile: Rules | None, floor: Rules, pack: Pack) -> Rules:
    """Saklama maskesi (`TenantMasking`): paketteki bütün varlıklar ve varsayılan profil ∪ tabanın özel kuralları
    MASKE kipinde — kurumun açtığı / kapattığı kuraldan bağımsız (bugünkü kural, ADR-033 / ADR-036)."""
    custom = _custom(floor.custom, profile.custom if profile else ())
    return Rules(entities={e.slug: EntityRule(True, "MASK") for e in pack.entities},
                 custom=tuple(replace(c, action="MASK") for c in custom))
