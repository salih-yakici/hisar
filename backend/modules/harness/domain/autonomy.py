"""Kademe 3'ün kapısı (OT O3, ADR-075): saf kurallar. Üç şartın hepsi — kural (görevde kendisi yapsın), ölçüm (yayındaki
sürümün değerlendirmesi, kurumun eşikleriyle), kimlik (yazma kullanıcının kendi hesabıyla, ADR-072 K1). Dört göz
isteği ayrıca (servis); tetikte yalnızca bu üç şart yeniden denetlenir."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from modules.harness.domain.tasks import AUTONOMOUS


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


@dataclass(frozen=True)
class History:
    """Kademe 4 için görevin kademe 3 geçmişi (OT O4): şu anki kademe, kademe 3'e son çıkış, pencere içindeki iniş,
    onaysız yazma ve başarısız sayısı."""
    level: int
    since: datetime | None
    lowerings: int
    writes: int
    failed: int


@dataclass(frozen=True)
class FullThresholds:
    """Kademe 4 kapısı (kısıtlar; pilot için kurum bazında iki yönde, TL 2026-10-19)."""
    min_days: int
    min_writes: int
    max_failure_pct: int
    max_lowerings: int


def check(tools: list[AutoTool], facts: EvalFacts | None, limits: Thresholds, now: datetime,
          full: bool = False) -> list[GateCheck]:  # noqa: FBT001, FBT002 DZ2 taban (ADR-094)
    """Kapının satırları (portal listesi ve tetikteki denetim aynı). `full`: kademe 4 — araçlar kuraldan değil
    asistanın onaylı yazma listesinden (her biri için soru ve kullanıcı kimliği)."""
    if full:
        first = GateCheck("rules", bool(tools), f"{len(tools)} onaylı yazma aracı" if tools
                          else "Asistanın bağlantılarında onaylı yazma aracı yok")
    else:
        first = GateCheck("rules", bool(tools), f"{len(tools)} araç “Görevde kendisi yapsın” kuralında" if tools
                          else "Bu görevin asistanının bağlantılarında “Görevde kendisi yapsın” kuralı yok")
    out = [first]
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


def check_full(history: History, limits: FullThresholds, org_on: bool, platform_on: bool,  # noqa: FBT001 DZ2 taban (ADR-094)
               now: datetime) -> list[GateCheck]:
    """Kademe 4'ün ek satırları: kademe 3'teki gerçek geçmiş ve kurumun izni."""
    if history.level < AUTONOMOUS or history.since is None:
        past = GateCheck("history", False, "Görev kademe 3'te değil")
    else:
        days = (now - history.since).days
        pct = round(100 * history.failed / history.writes) if history.writes else 0
        problems = [p for p, bad in (
            (f"{days} gündür kademe 3'te (en az {limits.min_days})", days < limits.min_days),
            (f"{history.writes} onaysız yazma (en az {limits.min_writes})", history.writes < limits.min_writes),
            (f"hata %{pct} (en çok %{limits.max_failure_pct})", pct > limits.max_failure_pct),
            (f"{history.lowerings} iniş (en çok {limits.max_lowerings})", history.lowerings > limits.max_lowerings))
            if bad]
        past = GateCheck("history", not problems, "; ".join(problems) if problems else
                         f"{days} gündür kademe 3'te, {history.writes} onaysız yazma, hata %{pct}")
    org = GateCheck("org", org_on and platform_on,
                    "Kurum tam otonomiye izin veriyor" if org_on and platform_on else
                    "Kurum ayarında “Tam otonomiye izin ver” kapalı" if platform_on else
                    "Tam otonomi bu kurumda platformca kapalı")
    return [past, org]


def passed(checks: list[GateCheck]) -> bool:
    return all(c.ok for c in checks)


def first_failure(checks: list[GateCheck]) -> str | None:
    """Tetikte kademe inişinin nedeni (portalda görünür)."""
    bad = next((c for c in checks if not c.ok), None)
    return None if bad is None else {"rules": "Kural kalktı", "eval": "Ölçüm kapısı tutmuyor",
                                     "cases": "Ölçümde araç sorusu eksik",
                                     "identity": "Bağlantı kurum kimliğine döndü",
                                     "history": "Kademe 3 geçmişi yetmiyor",
                                     "org": "Kurum izni kapalı"}[bad.key] + f": {bad.detail}"
