"""Karar (KS › Geçit akışı 5): kural ve anlam bulguları → sonuç, maskeli metin, engel etiketi ve Etkinlik bulguları.

- Uygulanan maske / engel → `masked` / `blocked`; yalnızca gözlenen (izle kipi) → `would_mask` / `would_block`;
  işaret her kipte yalnızca sayılır (`flagged`). Tabandan gelen kural her kipte uygulanır (uygulanan kurallarda).
- Konu yönlendirmesi (KYR): uygulanan → `redirected` (engellenmez, `CheckResult.redirect` konu kimlikleri), yalnızca
  gözlenen → `would_redirect`. Öncelik engel > maske > yönlendirme > işaret.
- Engelde ret metni tarafa göre (`Effective.refusal_for`).
- Yargıç yapılamadıysa (K3) istek geçer, `unchecked` bulgusu.
- Sayım: akışta aynı (tür, etiket, sonuç) çağrı ve taraf başına bir kez; girdide yalnızca son mesajın bulguları.
"""
from __future__ import annotations

from collections.abc import Sequence
from uuid import UUID

from modules.guard.contract import (
    Category,
    CheckResult,
    Finding,
    FindingKind,
    Outcome,
    RuleAction,
    RuleFinding,
    Rules,
    Side,
    Verdict,
)
from modules.guard.domain.engine import Judgement, RulePass, Targets
from modules.guard.domain.floor import Effective

UNCHECKED_LABEL = "judge"
TOPIC_BLOCK_LABEL = "GUARD_TOPIC"
SeenKey = tuple[str, str, str]


def category_block_label(category: Category) -> str:
    return f"GUARD_{category.value.upper()}"


def _rule(f: RuleFinding, side: Side, outcome: Outcome) -> Finding:
    return Finding(FindingKind.ENTITY if f.entity else FindingKind.CUSTOM, f.tag, side, outcome, f.count)


def _rule_findings(rules: RulePass, side: Side) -> list[Finding]:
    out = [_rule(f, side, Outcome.MASKED if f.action == "MASK" else Outcome.BLOCKED) for f in rules.applied.findings]
    if rules.applied.blocked is None:
        applied = {(f.tag, f.action) for f in rules.applied.findings}
        out += [_rule(f, side, Outcome.WOULD_MASK if f.action == "MASK" else Outcome.WOULD_BLOCK)
                for f in rules.observed.findings if (f.tag, f.action) not in applied]
    return out


_WOULD = {RuleAction.BLOCK: Outcome.WOULD_BLOCK, RuleAction.REDIRECT: Outcome.WOULD_REDIRECT}


def _semantic_outcome(applied: RuleAction, observed: RuleAction) -> Outcome | None:
    if applied == RuleAction.BLOCK:
        return Outcome.BLOCKED
    if applied == RuleAction.REDIRECT:
        return Outcome.REDIRECTED
    if applied == RuleAction.FLAG or observed == RuleAction.FLAG:
        return Outcome.FLAGGED
    return _WOULD.get(observed)


def _topic_action(rules: Rules, topic_id: str, side: Side) -> RuleAction:
    return next((t.action for t in rules.topics if t.id == topic_id and side in t.sides), RuleAction.OFF)


def _semantic_findings(effective: Effective, side: Side, judgement: Judgement, asked: Targets) -> list[Finding]:
    out: list[Finding] = []
    for c in Category:
        if c in judgement.categories and c in asked.categories:
            outcome = _semantic_outcome(effective.applied.category(side, c), effective.observed.category(side, c))
            if outcome is not None:
                out.append(Finding(FindingKind.CATEGORY, c.value, side, outcome))
    for t in asked.topics:
        if t.id in judgement.topics:
            outcome = _semantic_outcome(_topic_action(effective.applied, t.id, side),
                                        _topic_action(effective.observed, t.id, side))
            if outcome is not None:
                out.append(Finding(FindingKind.TOPIC, t.id, side, outcome))
    return out


def _verdict(findings: Sequence[Finding]) -> Verdict:
    outcomes = {f.outcome for f in findings}
    for outcome, verdict in ((Outcome.BLOCKED, Verdict.BLOCK), (Outcome.MASKED, Verdict.MASK),
                             (Outcome.REDIRECTED, Verdict.REDIRECT), (Outcome.FLAGGED, Verdict.FLAG)):
        if outcome in outcomes:
            return verdict
    return Verdict.ALLOW


def _blocked_by(rules: RulePass, semantic: Sequence[Finding]) -> str | None:
    if rules.applied.blocked is not None:
        return rules.applied.blocked.block_label
    hit = next((f for f in semantic if f.outcome == Outcome.BLOCKED), None)
    if hit is None:
        return None
    return TOPIC_BLOCK_LABEL if hit.kind == FindingKind.TOPIC else category_block_label(Category(hit.label))


def decide(effective: Effective, side: Side, text: str, rules: RulePass, judgement: Judgement | None,
           asked: Targets, *, unchecked: bool = False, profile_id: UUID | None = None) -> CheckResult:
    """Kural engeli varsa yargıca gidilmemiştir (`judgement` None)."""
    semantic = _semantic_findings(effective, side, judgement, asked) if judgement is not None else []
    findings = [*_rule_findings(rules, side), *semantic]
    if unchecked:
        findings.append(Finding(FindingKind.CATEGORY, UNCHECKED_LABEL, side, Outcome.UNCHECKED))
    verdict = _verdict(findings)
    blocked_by = _blocked_by(rules, semantic)
    blocked = verdict == Verdict.BLOCK
    redirect = () if blocked else tuple(f.label for f in semantic
                                        if f.kind == FindingKind.TOPIC and f.outcome == Outcome.REDIRECTED)
    return CheckResult(verdict, effective.mode, text if blocked_by else rules.applied.text, blocked_by,
                       tuple(findings), unchecked, effective.refusal_for(side) if blocked else None, profile_id,
                       redirect)


def seen_key(f: Finding) -> SeenKey:
    return (f.kind.value, f.label, f.outcome.value)


def countable(per_text: Sequence[Sequence[Finding]], side: Side) -> tuple[Finding, ...]:
    """Bir istekteki metinlerin bulgularından sayılacaklar: girdide yalnızca son mesaj (ajan turlarında geçmiş
    yeniden sayılmaz), çıktıda hepsi."""
    if not per_text:
        return ()
    if side == Side.INPUT:
        return tuple(per_text[-1])
    return tuple(f for findings in per_text for f in findings)
