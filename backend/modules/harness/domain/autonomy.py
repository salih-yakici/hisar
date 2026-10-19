"""Kademe 3'ün kapısı (OT O3, ADR-075): saf kurallar. Üç şartın hepsi — kural (görevde kendisi yapsın), ölçüm (yayındaki
sürümün değerlendirmesi, kurumun eşikleriyle), kimlik (yazma kullanıcının kendi hesabıyla, ADR-072 K1). Dört göz
isteği ayrıca (servis); tetikte yalnızca bu üç şart yeniden denetlenir."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class AutoTool:
    """Görevin `auto` kuralına giren araç: bağlantı (kısa ad, görünen ad), araç, kullanıcı kimlikli mi."""
    connection: str
    connection_name: str
    tool: str
    per_user: bool


@dataclass(frozen=True)
class EvalFacts:
    """Yayındaki sürümle biten son değerlendirme: geçme (%), kararsız soru (%), tekrar, bitiş, araç başına soru."""
    score: int
    unstable_pct: int
    repeats: int
    finished_at: datetime | None
    cases_per_tool: dict[str, int]


@dataclass(frozen=True)
class Thresholds:
    min_score: int
    max_unstable_pct: int
    min_repeats: int
    max_age_days: int
    cases_per_tool: int


@dataclass(frozen=True)
class GateCheck:
    key: str           # rules | eval | cases | identity
    ok: bool
    detail: str


def check(tools: list[AutoTool], facts: EvalFacts | None, limits: Thresholds, now: datetime) -> list[GateCheck]:
    """Kapının satırları (portal listesi ve tetikteki denetim aynı)."""
    out = [GateCheck("rules", bool(tools), f"{len(tools)} araç “Görevde kendisi yapsın” kuralında" if tools
                     else "Bu görevin asistanının bağlantılarında “Görevde kendisi yapsın” kuralı yok")]
    if facts is None:
        out.append(GateCheck("eval", False, "Yayındaki sürüm için biten değerlendirme yok"))
    else:
        age = (now - facts.finished_at).days if facts.finished_at else limits.max_age_days + 1
        problems = [p for p, bad in (
            (f"geçme %{facts.score} (en az %{limits.min_score})", facts.score < limits.min_score),
            (f"kararsız %{facts.unstable_pct} (en çok %{limits.max_unstable_pct})",
             facts.unstable_pct > limits.max_unstable_pct),
            (f"{facts.repeats} tekrar (en az {limits.min_repeats})", facts.repeats < limits.min_repeats),
            (f"{age} gün önce (en çok {limits.max_age_days})", age > limits.max_age_days)) if bad]
        out.append(GateCheck("eval", not problems, "; ".join(problems) if problems else
                             f"geçme %{facts.score}, kararsız %{facts.unstable_pct}, {facts.repeats} tekrar"))
    short = [f"{t.tool} ({(facts.cases_per_tool if facts else {}).get(t.tool, 0)}/{limits.cases_per_tool})"
             for t in tools if (facts.cases_per_tool if facts else {}).get(t.tool, 0) < limits.cases_per_tool]
    out.append(GateCheck("cases", bool(tools) and not short,
                         "Eksik soru: " + ", ".join(short) if short else "Her araç için yeterli soru"))
    org = sorted({t.connection_name for t in tools if not t.per_user})
    out.append(GateCheck("identity", bool(tools) and not org, "Kurum kimliğiyle bağlı: " + ", ".join(org) if org
                         else "Yazmalar kullanıcının kendi hesabıyla"))
    return out


def passed(checks: list[GateCheck]) -> bool:
    return all(c.ok for c in checks)


def first_failure(checks: list[GateCheck]) -> str | None:
    """Tetikte kademe inişinin nedeni (portalda görünür)."""
    bad = next((c for c in checks if not c.ok), None)
    return None if bad is None else {"rules": "Kural kalktı", "eval": "Ölçüm kapısı tutmuyor",
                                     "cases": "Ölçümde araç sorusu eksik",
                                     "identity": "Bağlantı kurum kimliğine döndü"}[bad.key] + f": {bad.detail}"
