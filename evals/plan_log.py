"""Plan kararlarının ölçüme bağlanması ve rapordaki bilgi satırları (GNS adım 4). Kullananlar
`patterns/run_retrieval.py` (arama kipi) ve `planning/run_planning.py` (çok adımlı iş, `triage`).

Kaynak motorun içeriksiz logu (`hisar.agent`): `agent.plan_forced` (`always`: False eşik yükseltmesi, True "Her zaman"
modu ya da zorunlu satır) ve `agent.plan` (`phase`: draft, clarify, ready, budget, budget_stop ...). Kayıt koşu kimliği
taşımaz; koşuya bağlam değişkeniyle bağlanır (`capture`), sıraya bakılmaz: eşzamanlı koşular karışmaz.

`ready` ve `stop` modelin beyanıdır: yanlışsa cevap hatasız ama eksiktir, bu yüzden ayrı sayılır (ai-quality şart 3)."""
from __future__ import annotations

import logging
from collections import Counter
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from contextvars import ContextVar

FORCED_EVENT, PLAN_EVENT = "agent.plan_forced", "agent.plan"
FIELDS = ("always", "phase", "reason", "executed", "remaining", "supported", "count", "decision", "goal_met")
_LOGGER = logging.getLogger("hisar.agent")


class Turns:
    """Bir koşunun olayları, tur tur. `turn` çağrılmazsa bütün koşu tek turdur."""

    def __init__(self) -> None:
        self.events: list[list[dict]] = [[]]

    def turn(self, index: int) -> None:
        if index:
            self.events.append([])

    def row(self) -> dict:
        """Son turun kararları (puan da son turundur) ve önceki bir turda soru soruldu mu."""
        return {**facts(self.events[-1]), "earlier_clarify": any(facts(e)["clarify"] for e in self.events[:-1])}


_RUN: ContextVar[Turns | None] = ContextVar("eval_plan_log", default=None)


class _Handler(logging.Handler):
    def emit(self, record: logging.LogRecord) -> None:
        run = _RUN.get()
        if run is not None and record.msg in (FORCED_EVENT, PLAN_EVENT):
            run.events[-1].append({"event": record.msg, **{k: v for k, v in record.__dict__.items() if k in FIELDS}})


@contextmanager
def listening() -> Iterator[None]:
    """Ölçüm boyunca dinler; sonda işleyici kalkar, logger seviyesi eski hâline döner."""
    handler, level = _Handler(logging.INFO), _LOGGER.level
    _LOGGER.addHandler(handler)
    _LOGGER.setLevel(logging.INFO)
    try:
        yield
    finally:
        _LOGGER.removeHandler(handler)
        _LOGGER.setLevel(level)


@contextmanager
def capture() -> Iterator[Turns]:
    """Bu bağlamda (ve ondan doğan asyncio görevlerinde) üretilen olaylar dönen nesneye yazılır."""
    turns = Turns()
    token = _RUN.set(turns)
    try:
        yield turns
    finally:
        _RUN.reset(token)


def facts(events: Sequence[dict]) -> dict:
    """Olaylar → kararlar. `chosen`: plan yükseltme olmadan açıldı (modelin kendi seçimi)."""
    forced = [e for e in events if e["event"] == FORCED_EVENT]
    phases = {e.get("phase"): e for e in events if e["event"] == PLAN_EVENT}
    cut = phases.get("budget_stop") or phases.get("budget") or {}
    return {"forced": any(not e.get("always") for e in forced), "always": any(e.get("always") for e in forced),
            "chosen": not forced and bool(phases.keys() & {"draft", "clarify", "ready"}),
            "clarify": "clarify" in phases, "ready": "ready" in phases,
            "budget": (phases.get("budget") or {}).get("reason"),
            "budget_stop": (phases.get("budget_stop") or {}).get("reason"),
            "goal_met": (phases.get("budget_stop") or {}).get("goal_met") is True,
            "executed": cut.get("executed"), "remaining": cut.get("remaining")}


# --- rapor ---

def _share(rows: Sequence[dict], ok: str) -> str:
    return f"{sum(r[ok] is True for r in rows)}/{len(rows)}" if rows else "—"


def _names(rows: Sequence[dict]) -> str:
    return ", ".join(f"{r['id']} ({r['rep']}. tekrar, {r['answer_id']})" for r in rows) or "yok"


def _reasons(rows: Sequence[dict], key: str) -> str:
    found = Counter(r["plan_log"][key] for r in rows if r["plan_log"][key])
    return ", ".join(f"{k} {n}" for k, n in sorted(found.items())) or "yok"


def lines(rows: Sequence[dict], group: Sequence[str], ok: str, clarified: str) -> list[str]:
    """Bilgi satırları (eşik yok). `ok`: geçti alanı; `clarified`: cevap adımlarından okunan soru işareti (logla
    karşılaştırılır). `plan_log`'u olmayan satır (ağ hatası) sayılmaz."""
    rows = [r for r in rows if r.get("plan_log")]
    out = ["", "## Plan kararları ve gereksiz soru (bilgi, eşik yok)", "",
           "Zorunlu: araç eşiğiyle yükseltme; seçim: planı model açtı. \"Soru\" plana geçip soruyla biten koşudur. "
           "\"Doğru\", o koşuların geçenidir: soru 0 olsa da cevabın doğruluğu ayrıca okunur. `ready` ve `stop` "
           "(hedefe ulaşıldı ya da ulaşılmadı) modelin beyanıdır.", "",
           "| Grup | Koşu | Geçen | Zorunlu yükseltme | soru | doğru | Modelin seçimi | soru | doğru | `ready` | doğru "
           "| Bütçe kesti | Bütçe dolu + `stop`: hedefe ulaşıldı | ulaşılmadı |", "|" + "---|" * 14]
    for name in dict.fromkeys("/".join(str(r[k]) for k in group) for r in rows):
        own = [r for r in rows if "/".join(str(r[k]) for k in group) == name]
        cells = [name, str(len(own)), _share(own, ok)]
        for source in ("forced", "chosen"):
            sel = [r for r in own if r["plan_log"][source]]
            cells += [str(len(sel)), str(sum(r["plan_log"]["clarify"] for r in sel)), _share(sel, ok)]
        ready = [r for r in own if r["plan_log"]["ready"]]
        cells += [str(len(ready)), _share(ready, ok), str(sum(bool(r["plan_log"]["budget"]) for r in own))]
        halted = [r["plan_log"]["goal_met"] for r in own if r["plan_log"]["budget_stop"]]
        cells += [str(sum(halted)), str(len(halted) - sum(halted))]
        out.append(f"| {' | '.join(cells)} |")
    forced = [r for r in rows if r["plan_log"]["forced"]]
    stopped = [r for r in rows if r["plan_log"]["budget_stop"]]
    asked = sum(r["plan_log"]["clarify"] for r in forced)
    summary = (f"Zorunlu yükseltme {len(forced)}, soruyla biten {asked}, doğru cevap {_share(forced, ok)}." if forced
               else "Zorunlu yükseltme 0: ürün düzeltmesinin kanıtı bu koşuda yok, yalnız testlerde.")
    out += ["", summary,
            f"Bütçe nedeni: {_reasons(rows, 'budget')}. Bütçe dolu + `stop`: {_reasons(rows, 'budget_stop')}."]
    earlier = sum(r["plan_log"]["earlier_clarify"] for r in rows)
    if earlier:
        out.append(f"Önceki bir turu soruyla biten koşu: {earlier} (yukarıda sayılmadı).")
    silent = sum(bool(r.get(clarified)) and not r["plan_log"]["clarify"] and not r["plan_log"]["earlier_clarify"]
                 for r in rows)
    if silent:
        out.append(f"**UYARI: {silent} koşuda soru adımı var, plan kaydı yok** (`{PLAN_EVENT}` adı ya da alanları "
                   "değişti mi; bu tablo eksik).")
    out += ["", f"Soruyla biten: {_names([r for r in rows if r['plan_log']['clarify']])}.",
            f"`ready` ile bitip kalan: {_names([r for r in rows if r['plan_log']['ready'] and r[ok] is not True])}.",
            "", "Elle okunacak (bütçe doldu, model `stop` dedi, adım kaldı, bütçe notu çıkmadı):"]
    return out + ([_halted(r) for r in stopped] or ["- yok"])


def _halted(r: dict) -> str:
    plan = r["plan_log"]
    said = "dedi" if plan["goal_met"] else "demedi (cevap yapılmayanı söylemeli)"
    return (f"- {_names([r])}: {plan['budget_stop']}, koşan {plan['executed']}, kalan {plan['remaining']}; model "
            f"hedefe ulaşıldı {said}")
