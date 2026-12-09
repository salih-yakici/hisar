"""Kural ve anlam katmanlarının girdisi (KS › Geçit akışı 3–4): kural katmanı uygulanan ve gözlenen kurallarla
ayrı koşar (izle kipinde "uygulansaydı"); yargıca yalnızca o taraf için etkin kategori ya da konu varsa gidilir.

Araç çağrısı argümanı: akışsız yanıtta kural katmanı tam uygulanır; akışta LiteLLM argümanı dönüştürmez, akış sonunda
yalnızca engel incelemesi yapar (`unified_guardrail.py`). Bugünkü içerik filtresi de akışta argümanı maskelemiyor.
"""
from __future__ import annotations

from dataclasses import dataclass

from modules.guard.contract import Category, Pack, RuleAction, RuleResult, Side, Topic, evaluate_rules
from modules.guard.domain.floor import Effective


@dataclass(frozen=True)
class RulePass:
    applied: RuleResult
    observed: RuleResult


@dataclass(frozen=True)
class Targets:
    """Yargıca sorulacaklar: gözlenen kurallarda o tarafta kapalı olmayan kategoriler ve konular."""
    categories: frozenset[Category]
    topics: tuple[Topic, ...]

    def __bool__(self) -> bool:
        return bool(self.categories or self.topics)


@dataclass(frozen=True)
class Judgement:
    """Yargıcın kararı: tespit edilen kategoriler ve konu kimlikleri (yalnızca sorulanlar sayılır)."""
    categories: frozenset[Category]
    topics: frozenset[str]


def rule_pass(effective: Effective, pack: Pack, text: str, side: Side) -> RulePass:
    applied = evaluate_rules(effective.applied, pack, text, side)
    observed = applied if effective.observed == effective.applied else evaluate_rules(effective.observed, pack, text,
                                                                                      side)
    return RulePass(applied, observed)


def tool_arguments_pass(effective: Effective, pack: Pack, text: str, side: Side, *, streaming: bool) -> RulePass:
    """Araç argümanı: akışta yalnızca engel (maske yok, metin aynen); akışsız tam kural katmanı."""
    full = rule_pass(effective, pack, text, side)
    if not streaming:
        return full

    def block_only(r: RuleResult) -> RuleResult:
        return RuleResult(text, r.blocked, (r.blocked,) if r.blocked else ())
    return RulePass(block_only(full.applied), block_only(full.observed))


def targets(effective: Effective, side: Side) -> Targets:
    rules = effective.observed
    return Targets(frozenset(c for c, a in rules.categories(side).items() if a != RuleAction.OFF),
                   tuple(t for t in rules.topics if side in t.sides and t.action != RuleAction.OFF))
