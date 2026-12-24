"""Kural ve anlam katmanlarının girdisi (KS › Geçit akışı 3–4): kural katmanı uygulanan ve gözlenen kurallarla
ayrı koşar (izle kipinde "uygulansaydı"); yargıca yalnızca o taraf için etkin kategori ya da konu varsa gidilir.

Araç çağrısı argümanı (TL kararı F2): hiçbir yolda maskelenmez. Geçitte istekteki geçmiş argüman denetlenmez; cevaptaki
argümana yalnızca ENGEL kuralı uygulanır (`gateway_tool_arguments_pass`; metin aynen, maske bulgusu yok). Akışta engel
kararı akış sonunda gelir, harness aracı yalnızca hatasız akışta çalıştırır.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from modules.guard.contract import Category, Pack, RuleAction, RuleResult, Rules, Side, Topic, evaluate_rules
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


def merged(judgements: Sequence[Judgement]) -> Judgement:
    """Aynı metnin pencerelerinin kararları: birinde bulunan, metinde bulunmuştur."""
    return Judgement(frozenset[Category]().union(*(j.categories for j in judgements)),
                     frozenset[str]().union(*(j.topics for j in judgements)))


def rule_pass(effective: Effective, pack: Pack, text: str, side: Side) -> RulePass:
    applied = evaluate_rules(effective.applied, pack, text, side)
    observed = applied if effective.observed == effective.applied else evaluate_rules(effective.observed, pack, text,
                                                                                      side)
    return RulePass(applied, observed)


def gateway_tool_arguments_pass(effective: Effective, pack: Pack, text: str) -> RulePass:
    """Geçit cevabındaki araç argümanı (`messages.argument_text`): yalnızca ENGEL kuralı (metin aynen, maske bulgusu
    yok). Argüman hiçbir yolda maskelenmez (TL kararı F2)."""
    full = rule_pass(effective, pack, text, Side.OUTPUT)

    def block_only(r: RuleResult) -> RuleResult:
        return RuleResult(text, r.blocked, (r.blocked,) if r.blocked else ())
    return RulePass(block_only(full.applied), block_only(full.observed))


def _targets(rules: Rules, side: Side) -> Targets:
    return Targets(frozenset(c for c, a in rules.categories(side).items() if a != RuleAction.OFF),
                   tuple(t for t in rules.topics if side in t.sides and t.action != RuleAction.OFF))


def targets(effective: Effective, side: Side) -> Targets:
    """Yargıca sorulacaklar (gözlenen kurallar: izle kipinde de sayılsın)."""
    return _targets(effective.observed, side)


def enforced_targets(effective: Effective, side: Side) -> Targets:
    """Uygulanan kurallardaki hedefler: boşsa yargıcı beklemek gerekmez (izle kipinde arka planda koşar; taban
    zorluyorsa beklenir)."""
    return _targets(effective.applied, side)
