"""Denetim raporu (KS › Uçlar › Dış): bir denetimin sonucu + kırılımı (kategori, KVKK varlığı, özel kural, konu) ve
OpenAI uyumlu moderasyon eşlemesi. Dış koruma API'si (`/v1/guard/check`, `/v1/moderations`) bu biçimi taşır.

- **Tespit:** bulgunun sonucu işaret, yönlendirme, engel ya da izle kipinde "uygulansaydı engellenirdi /
  yönlendirilirdi"; kipten bağımsız (konu yakalandı: `safe = false`, moderasyonda `flagged`). Maske tespit sayılmaz
  (metin maskelenmiş döner).
- **Kategori ve konu kırılımı:** yalnızca o tarafta yargıca sorulanlar (profil ∪ taban, kapalı olmayan); `action`
  gözlenen kural (taban ∪ profil). Kapalı kategori denetlenmez, listede yoktur.
- **Moderasyon:** yargıç ikili karar verir: puan 1.0 / 0.0. Eşlenmeyen OpenAI anahtarları `false`.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from modules.guard.contract import (
    Category,
    CheckResult,
    EntityAction,
    Finding,
    FindingKind,
    Outcome,
    RuleAction,
    RuleKind,
    Side,
    Verdict,
    pattern_name,
)
from modules.guard.domain.engine import Targets
from modules.guard.domain.floor import Effective

DETECTED = frozenset({Outcome.FLAGGED, Outcome.REDIRECTED, Outcome.BLOCKED, Outcome.WOULD_REDIRECT,
                      Outcome.WOULD_BLOCK})
_BLOCKING = frozenset({Outcome.BLOCKED, Outcome.WOULD_BLOCK})

# OpenAI `omni-moderation` kategori anahtarları (yanıtta hepsi döner) ve bizim kategorilerimizin eşlemesi
MODERATION_CATEGORIES = ("harassment", "harassment/threatening", "hate", "hate/threatening", "illicit",
                         "illicit/violent", "self-harm", "self-harm/intent", "self-harm/instructions", "sexual",
                         "sexual/minors", "violence", "violence/graphic")
MODERATION_MAP: Mapping[Category, tuple[str, ...]] = {
    Category.INSULT: ("harassment",),
    Category.THREAT: ("harassment/threatening", "violence"),
    Category.HATE: ("hate",),
    Category.SELF_HARM: ("self-harm",),
    Category.SEXUAL: ("sexual",),
}


@dataclass(frozen=True)
class CategoryItem:
    category: Category
    detected: bool
    action: RuleAction


@dataclass(frozen=True)
class TopicItem:
    id: str
    label: str
    detected: bool
    action: RuleAction


@dataclass(frozen=True)
class EntityItem:
    """KVKK varlığı: paket etiketi, eşleşme sayısı ve eylemi."""
    label: str
    count: int
    action: EntityAction


@dataclass(frozen=True)
class RuleItem:
    """Kurumun özel kuralı: saklanabilir etiket (kural değeri yok), türü, eşleşme sayısı ve eylemi."""
    label: str
    kind: RuleKind
    count: int
    action: EntityAction


@dataclass(frozen=True)
class CheckReport:
    result: CheckResult
    categories: tuple[CategoryItem, ...]
    topics: tuple[TopicItem, ...]
    entities: tuple[EntityItem, ...]
    rules: tuple[RuleItem, ...]

    @property
    def flagged(self) -> bool:
        """Kategori, konu (yönlendirme dahil) ya da engel kuralı yakalandı (izle kipinde de)."""
        return any(f.outcome in DETECTED for f in self.result.findings)

    @property
    def masked_text(self) -> str | None:
        """Uygulanan maskeyle metin; engellenen metin dönmez."""
        return None if self.result.verdict == Verdict.BLOCK else self.result.text


def _detected(findings: tuple[Finding, ...], kind: FindingKind) -> frozenset[str]:
    return frozenset(f.label for f in findings if f.kind == kind and f.outcome in DETECTED)


def _action(f: Finding) -> EntityAction:
    return EntityAction.BLOCK if f.outcome in _BLOCKING else EntityAction.MASK


def breakdown(effective: Effective, side: Side, result: CheckResult, asked: Targets) -> CheckReport:
    findings = result.findings
    categories = _detected(findings, FindingKind.CATEGORY)
    topics = _detected(findings, FindingKind.TOPIC)
    observed = effective.observed
    # özel kural bulguları yalnızca gözlenen kurallardan çıkar (gözlenen ⊇ uygulanan): etiket her zaman eşlenir
    kinds: dict[str, RuleKind] = {pattern_name(c.label): c.kind for c in observed.custom}
    return CheckReport(
        result,
        tuple(CategoryItem(c, c.value in categories, observed.category(side, c))
              for c in Category if c in asked.categories),
        tuple(TopicItem(t.id, t.label, t.id in topics, t.action) for t in asked.topics),
        tuple(EntityItem(f.label, f.count, _action(f)) for f in findings if f.kind == FindingKind.ENTITY),
        tuple(RuleItem(f.label, kinds[f.label], f.count, _action(f)) for f in findings
              if f.kind == FindingKind.CUSTOM))


def moderation(r: CheckReport) -> dict[str, bool]:
    """OpenAI kategori anahtarı → tespit edildi mi (eşlenmeyenler `false`)."""
    hits = {name for item in r.categories if item.detected for name in MODERATION_MAP.get(item.category, ())}
    return {name: name in hits for name in MODERATION_CATEGORIES}
