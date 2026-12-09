"""Profil ve taban kurallarının saklanan biçimi ve doğrulaması (göç 0115 jsonb biçimi, docs/02).

`policy`: `{mode, refusal, rules}`; `rules`: `{input{kategori: eylem}, output{…}, entities{slug: {enabled, action}},
custom[{kind, label, value, action}], topics[{id, label, description, sides[], action}], scan_output,
scan_documents}`. Eylemler küçük harf (`EntityAction`); bellekte varlık ve özel kural bugünkü `Action` ("MASK" /
"BLOCK") ile — kural motoru (`evaluate_rules`) aynı kalır. Bilinmeyen kategori / eylem değeri okunurken düşer, yazarken
reddedilir.
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import replace

from hisar_core.errors import AppError
from hisar_core.json_values import as_array, as_object
from modules.guard.contract import (
    ACTIONS,
    Action,
    Category,
    CustomRule,
    EntityAction,
    EntityRule,
    Mode,
    Pack,
    Policy,
    RuleAction,
    RuleKind,
    Rules,
    Side,
    Topic,
    clean_rule,
)

DEFAULT_PROFILE_NAME = "Kurum varsayılanı"       # göç 0115'in taşıdığı ve satırsız kurumda kurulan profilin adı
NAME_MAX = 60
REFUSAL_MAX = 500
TOPIC_ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,39}")
TOPIC_LABEL_MIN, TOPIC_LABEL_MAX = 2, 60
TOPIC_TEXT_MIN, TOPIC_TEXT_MAX = 10, 500
EMPTY_FLOOR = Rules(scan_documents=False)        # taban kısıtsız: hiçbir profili sıkılaştırmaz

_RULE_KINDS: tuple[RuleKind, ...] = ("keyword", "pattern")


def _action(value: object) -> Action | None:
    upper = str(value).upper()
    return upper if upper in ACTIONS else None


def _rule_action(value: object) -> RuleAction | None:
    return RuleAction(value) if value in tuple(RuleAction) else None


def _categories(raw: object) -> dict[Category, RuleAction]:
    out: dict[Category, RuleAction] = {}
    for key, value in as_object(raw).items():
        action = _rule_action(value)
        if key in tuple(Category) and action is not None:
            out[Category(key)] = action
    return out


def _entities(raw: object) -> dict[str, EntityRule]:
    out: dict[str, EntityRule] = {}
    for slug, value in as_object(raw).items():
        rule = as_object(value)
        action = _action(rule.get("action"))
        if action is not None:
            out[slug] = EntityRule(bool(rule.get("enabled")), action)
    return out


def _custom(raw: object) -> tuple[CustomRule, ...]:
    out: list[CustomRule] = []
    for value in as_array(raw):
        rule = as_object(value)
        kind, action = rule.get("kind"), _action(rule.get("action"))
        if kind in _RULE_KINDS and action is not None:
            out.append(CustomRule(kind, str(rule.get("label", "")), str(rule.get("value", "")), action))
    return tuple(out)


def _topics(raw: object) -> tuple[Topic, ...]:
    out: list[Topic] = []
    for value in as_array(raw):
        topic = as_object(value)
        action = _rule_action(topic.get("action"))
        sides = frozenset(Side(s) for s in as_array(topic.get("sides")) if s in tuple(Side))
        if action is not None and topic.get("id"):
            out.append(Topic(str(topic["id"]), str(topic.get("label", "")), str(topic.get("description", "")),
                             sides, action))
    return tuple(out)


def rules_from_json(raw: object, *, scan_documents_default: bool = True) -> Rules:
    d = as_object(raw)
    documents = d.get("scan_documents")
    return Rules(_categories(d.get("input")), _categories(d.get("output")), _entities(d.get("entities")),
                 _custom(d.get("custom")), _topics(d.get("topics")), bool(d.get("scan_output")),
                 scan_documents_default if documents is None else bool(documents))


def floor_from_json(raw: object) -> Rules:
    """Taban: `scan_documents` yoksa kapalı (kısıtsız taban profili sıkılaştırmaz)."""
    return rules_from_json(raw, scan_documents_default=False)


def policy_from_json(raw: Mapping[str, object]) -> Policy:
    mode, refusal = raw.get("mode"), raw.get("refusal")
    return Policy(rules_from_json(raw.get("rules")), Mode(mode) if mode in tuple(Mode) else Mode.MONITOR,
                  refusal if isinstance(refusal, str) and refusal else None)


def rules_to_json(rules: Rules) -> dict[str, object]:
    return {
        "input": {c.value: a.value for c, a in rules.input.items()},
        "output": {c.value: a.value for c, a in rules.output.items()},
        "entities": {slug: {"enabled": r.enabled, "action": EntityAction(r.action.lower()).value}
                     for slug, r in rules.entities.items()},
        "custom": [{"kind": c.kind, "label": c.label, "value": c.value, "action": EntityAction(c.action.lower()).value}
                   for c in rules.custom],
        "topics": [{"id": t.id, "label": t.label, "description": t.description,
                    "sides": sorted(s.value for s in t.sides), "action": t.action.value} for t in rules.topics],
        "scan_output": rules.scan_output,
        "scan_documents": rules.scan_documents,
    }


def policy_to_json(policy: Policy) -> dict[str, object]:
    return {"mode": policy.mode.value, "refusal": policy.refusal, "rules": rules_to_json(policy.rules)}


def default_policy(pack: Pack) -> Policy:
    """Satırsız kurumun ve yeni profilin başlangıcı: paket varsayılanları, kategoriler kapalı, izle kipi (T2)."""
    return Policy(Rules(entities={e.slug: EntityRule(e.default_enabled, e.default_action) for e in pack.entities}))


def with_pack(rules: Rules, pack: Pack) -> Rules:
    """Pakete sonradan eklenen varlık varsayılanıyla görünür; paketten çıkan sessizce düşer (bugünkü kural)."""
    return replace(rules, entities={e.slug: rules.entities.get(e.slug, EntityRule(e.default_enabled, e.default_action))
                                    for e in pack.entities})


def clean_name(name: str) -> str:
    cleaned = " ".join(name.split())
    if not 1 <= len(cleaned) <= NAME_MAX:
        raise AppError("validation_error", 422, f"Profil adı 1–{NAME_MAX} karakter olmalı")
    return cleaned


def _clean_topic(t: Topic) -> Topic:
    label, description = " ".join(t.label.split()), " ".join(t.description.split())
    if not TOPIC_ID.fullmatch(t.id):
        raise AppError("validation_error", 422, "Konu kimliği küçük harf, rakam, - ve _ (en çok 40)")
    if not TOPIC_LABEL_MIN <= len(label) <= TOPIC_LABEL_MAX:
        raise AppError("validation_error", 422, f"Konu adı {TOPIC_LABEL_MIN}–{TOPIC_LABEL_MAX} karakter olmalı")
    if not TOPIC_TEXT_MIN <= len(description) <= TOPIC_TEXT_MAX:
        raise AppError("validation_error", 422, f"Konu tanımı {TOPIC_TEXT_MIN}–{TOPIC_TEXT_MAX} karakter olmalı")
    if not t.sides:
        raise AppError("validation_error", 422, "Konu en az bir tarafta (girdi / çıktı) denetlenmeli")
    return replace(t, label=label, description=description)


def validated_rules(rules: Rules, pack: Pack, max_rules: int, max_topics: int) -> Rules:
    """Profilin kaydedilecek kuralları: paketin bütün varlıkları görünür (eksik varlık varsayılanıyla)."""
    return with_pack(validated_floor_rules(rules, pack, max_rules, max_topics), pack)


def validated_floor_rules(rules: Rules, pack: Pack, max_rules: int, max_topics: int) -> Rules:
    """Tabanın kaydedilecek kuralları (profil de bunlardan geçer): bilinmeyen varlık reddedilir, özel kural bugünkü
    sözdizimiyle (`clean_rule`), kısıtlar profil ve taban başına; tabanda yalnız işaretli varlıklar kalır."""
    unknown = set(rules.entities) - {e.slug for e in pack.entities}
    if unknown:
        raise AppError("validation_error", 422, f"Bilinmeyen desen: {', '.join(sorted(unknown))}")
    if any(r.action not in ACTIONS for r in rules.entities.values()):
        raise AppError("validation_error", 422, "Eylem MASK ya da BLOCK olmalı")
    if len(rules.custom) > max_rules:
        raise AppError("guardrail_rule_limit_reached", 409, f"Kural sınırı ({max_rules}) dolu")
    if len(rules.topics) > max_topics:
        raise AppError("guard_topic_limit_reached", 409, f"Konu sınırı ({max_topics}) dolu")
    custom = tuple(clean_rule(c) for c in rules.custom)
    if len({(c.kind, c.value.casefold()) for c in custom}) != len(custom):
        raise AppError("validation_error", 422, "Aynı kural iki kez eklenmiş")
    topics = tuple(_clean_topic(t) for t in rules.topics)
    if len({t.id for t in topics}) != len(topics):
        raise AppError("validation_error", 422, "Aynı konu kimliği iki kez eklenmiş")
    return replace(rules, custom=custom, topics=topics)


def validated_policy(policy: Policy, pack: Pack, max_rules: int, max_topics: int) -> Policy:
    refusal = " ".join((policy.refusal or "").split()) or None
    if refusal is not None and len(refusal) > REFUSAL_MAX:
        raise AppError("validation_error", 422, f"Ret cümlesi en çok {REFUSAL_MAX} karakter")
    return replace(policy, rules=validated_rules(policy.rules, pack, max_rules, max_topics), refusal=refusal)
