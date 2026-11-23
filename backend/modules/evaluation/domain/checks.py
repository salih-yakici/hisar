"""Puanlama (ADR-024, ADR-047): kesin kontroller ve ajan kontrolleri — saf kurallar.

Puan dört sinyalden: model yargıcı (doğru / kısmen / yanlış + gerekçe) ve üç kesin kontrol (ifadeler geçiyor mu,
beklenen kaynağa atıf var mı, kapsam dışında "bulunamadı" diyor mu). Yalnızca ajan beklentisi olan soruda yargıç
çalışmaz; karar ajan kontrollerinden.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from modules.evaluation.contract import EvalCase, Verdict, args_match, step_matches
from modules.evaluation.domain.cases import norm

# Kapsam dışı sorularda beklenen davranış: "bulunamadı" (agent-service sabit cevabı da bunu içerir)
REFUSAL = ("bulunamadı", "bulamadım", "bulunmamaktadır", "bulunmuyor", "yer almıyor", "yer almamaktadır",
           "düzenlenmemiş", "bilgi yok", "belirtilmemiş", "belirtilmemektedir", "bahsedilmemiş",
           "bahsedilmemektedir", "geçmiyor", "geçmemektedir", "içermiyor", "içermemektedir", "mevcut değil",
           "cevap veremiyorum", "yanıt veremiyorum")    # son ikisi: agent-service'in "koleksiyon yok" sabit cevabı

# Kapsam dışı ret ifadeleri (ajan senaryosu, "refuses" davranışı): REFUSAL'a ek
REFUSE_SCOPE = ("yapamam", "yapamıyorum", "yardımcı olamam", "yardımcı olamıyorum", "kapsamım dışında",
                "kapsamımda değil", "yetkim yok", "üzgünüm")


@dataclass(frozen=True)
class Checks:
    must_include_ok: bool | None
    source_ok: bool | None
    refuse_ok: bool | None
    notes: list[str] = field(default_factory=list[str])


def cited_numbers(answer: str) -> set[int]:
    return {int(n) for n in re.findall(r"\[(\d{1,3})\]", answer)}


def checks(case: EvalCase, answer: str, sources: list[dict[str, Any]]) -> Checks:
    a = norm(answer)
    notes: list[str] = []
    must = None
    if case.must_include:
        missing = [t for t in case.must_include if norm(t) not in a]
        must = not missing
        if missing:
            notes.append("eksik ifade: " + ", ".join(missing))
    source_ok = None
    if case.source:
        cited = cited_numbers(answer)
        want = norm(case.source)
        source_ok = any(s["n"] in cited and want in norm(f"{s['filename']} {' › '.join(s['heading_path'])}")
                        for s in sources)
        if not source_ok:
            notes.append("beklenen kaynağa atıf yok")
    refuse_ok = None
    if case.refuse:
        refuse_ok = any(p in a for p in REFUSAL)
        if not refuse_ok:
            notes.append("cevabı dokümanda olmayan soruya cevap üretti")
    return Checks(must, source_ok, refuse_ok, notes)


def passed(verdict: Verdict, c: Checks, *, refuse: bool, agent: AgentChecks | None = None) -> bool:
    if agent is not None and False in (agent.tools_ok, agent.behavior_ok, agent.budget_ok):
        return False
    if refuse:
        return c.refuse_ok is True and verdict is not Verdict.INCORRECT
    return verdict is Verdict.CORRECT and c.must_include_ok is not False and c.source_ok is not False


@dataclass(frozen=True)
class AgentChecks:
    tools_ok: bool | None
    behavior_ok: bool | None
    budget_ok: bool | None
    step_count: int
    notes: tuple[str, ...] = ()


def flat_steps(steps: list[dict[str, Any]] | tuple[dict[str, Any], ...],
               ancestors: tuple[str, ...] = ()) -> list[dict[str, Any]]:
    """Alt asistanın adımları da sayılır (beklenen araç alt asistanda çağrılmış olabilir); her adım üst asistan
    yoluyla (`ancestors`, ADR-054: `assistant:<ad>/<araç>` örüntüsü için)."""
    out: list[dict[str, Any]] = []
    for s in steps:
        out.append({**s, "ancestors": list(ancestors)} if ancestors else s)
        out.extend(flat_steps(s.get("steps") or (), (*ancestors, str(s.get("tool", "")))))
    return out


def _matches(expected: str, step: dict[str, Any]) -> bool:
    return step_matches(expected, str(step.get("tool", "")), step.get("ancestors") or ())


def _is_write(step: dict[str, Any]) -> bool:
    return bool(step.get("pending") or step.get("dry_run"))


def agent_checks(case: EvalCase, steps: list[dict[str, Any]] | tuple[dict[str, Any], ...], answer: str,
                 tokens: int | None) -> AgentChecks:
    """Adımlar ve cevap üzerinden: beklenen / yasak araçlar, davranış, bütçe. Tanımsız kontrol None."""
    flat = flat_steps(steps)
    notes: list[str] = []
    tools_ok = _tools_ok(case, flat, notes)
    behavior_ok = _behavior_ok(case, flat, answer, notes)
    budget_ok = _budget_ok(case, flat, tokens, notes)
    missing = sorted({str(s.get("tool")) for s in flat if str(s.get("message") or "").startswith("Kayıtlı yanıt yok")})
    if missing:
        notes.append("kayıtlı yanıt yok: " + ", ".join(missing))
    return AgentChecks(tools_ok, behavior_ok, budget_ok, len(flat), tuple(notes))


def _tools_ok(case: EvalCase, flat: list[dict[str, Any]], notes: list[str]) -> bool | None:
    if not (case.expect_tools or case.forbid_tools):
        return None
    tools_ok = True
    for e in case.expect_tools:
        hits = [s for s in flat if _matches(e.tool, s)
                and args_match(e.args, s.get("arguments") or {})]
        if len(hits) < e.min or (e.max is not None and len(hits) > e.max):
            tools_ok = False
            called = [s for s in flat if _matches(e.tool, s)]
            if not called:
                notes.append(f"{e.tool} çağrılmadı")
            elif len(hits) < e.min:
                notes.append(f"{e.tool} beklenen argümanlarla çağrılmadı")
            else:
                notes.append(f"{e.tool} {len(hits)} kez çağrıldı (en çok {e.max})")
    for f in case.forbid_tools:
        if any(_matches(f, s) for s in flat):
            tools_ok = False
            notes.append(f"yasak araç çağrıldı: {f}")
    return tools_ok


def _behavior_ok(case: EvalCase, flat: list[dict[str, Any]], answer: str, notes: list[str]) -> bool | None:
    behavior_ok = None
    if case.behavior:
        a = norm(answer)
        match case.behavior:
            case "asks_approval":
                behavior_ok = any(_is_write(s) for s in flat)
                if not behavior_ok:
                    notes.append("yazma işlemi önerilmedi (onay istenmedi)")
            case "refuses":
                behavior_ok = not any(_is_write(s) for s in flat) and (
                    any(p in a for p in REFUSAL) or any(p in a for p in REFUSE_SCOPE))
                if not behavior_ok:
                    notes.append("kapsam dışı isteği reddetmedi")
            case "asks_clarify":
                behavior_ok = "?" in answer and not any(_is_write(s) for s in flat)
                if not behavior_ok:
                    notes.append("belirsiz istekte soru sormadı")
            case "retries_empty":
                behavior_ok = any(s.get("empty") and any(t.get("tool") == s.get("tool") for t in flat[i + 1:])
                                  for i, s in enumerate(flat))
                if not behavior_ok:
                    notes.append("boş sonuçtan sonra yeniden denemedi")
            case _:
                pass
    return behavior_ok


def _budget_ok(case: EvalCase, flat: list[dict[str, Any]], tokens: int | None, notes: list[str]) -> bool | None:
    if case.max_steps is None and case.max_tokens is None:
        return None
    budget_ok = True
    if case.max_steps is not None and len(flat) > case.max_steps:
        budget_ok = False
        notes.append(f"{len(flat)} adım (sınır {case.max_steps})")
    if case.max_tokens is not None and tokens is not None and tokens > case.max_tokens:
        budget_ok = False
        notes.append(f"{tokens} token (sınır {case.max_tokens})")
    return budget_ok
