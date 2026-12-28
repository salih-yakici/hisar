"""Plan kararlarının ölçüme bağlanması ve rapordaki bilgi satırları (GNS adım 4). Kullananlar
`patterns/run_retrieval.py` (arama kipi) ve `planning/run_planning.py` (çok adımlı iş, `triage`).

Kaynak motorun içeriksiz logu (`hisar.agent`): `agent.plan_forced` (`always`: False eşik yükseltmesi, True "Her zaman"
modu ya da zorunlu satır) ve `agent.plan` (`phase`: draft, clarify, ready, budget, budget_stop ...). Kayıt koşu kimliği
taşımaz; koşuya bağlam değişkeniyle bağlanır (`capture`), sıraya bakılmaz: eşzamanlı koşular karışmaz.

`ready` ve `stop` modelin beyanıdır: yanlışsa cevap hatasız ama eksiktir, bu yüzden ayrı sayılır (ai-quality şart 3).
Boş aramayla gelen `ready` (`supported` 0, KDT) da ayrıdır: yanlışsa asistan var olan bilgiye "bulamadım" der."""
from __future__ import annotations

import logging
from collections import Counter
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from contextvars import ContextVar

FORCED_EVENT, PLAN_EVENT = "agent.plan_forced", "agent.plan"
FIELDS = ("always", "phase", "reason", "executed", "remaining", "supported", "count", "decision", "goal_met",
          "steps", "status", "turn_results")
RESULTS = ("sent", "too_large", "no_results")       # ürünün `ReviewResults` kodları (KDT3): turun sonuçları gitti mi
UNKNOWN = "bilinmiyor"
SPENT_BY_REVIEW = {"time", "tokens", "run_tokens"}  # gözden geçirmenin kendisi de doldurabilir
OVER_LIMIT = "required_over_limit"     # zorunlu satır adım sınırını aştı: planı model seçmedi, taslak hiç denenmedi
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
    """Olaylar → kararlar. `chosen`: plan yükseltme olmadan açıldı (modelin kendi seçimi). `undrafted`: plan yolu
    (yükseltme, seçim, "Her zaman") plan, soru ve `ready` olmadan bitti; taslağın neden kodu, kodu olmayan eski
    kayıtta durumu. KDT3 öncesi saklanan cevapta yalnız yükseltmede dolu."""
    forced = [e for e in events if e["event"] == FORCED_EVENT]
    phases = {e.get("phase"): e for e in events if e["event"] == PLAN_EVENT}
    cut = phases.get("budget_stop") or phases.get("budget") or {}
    upgraded, draft = any(not e.get("always") for e in forced), phases.get("draft") or {}
    undrafted = bool(forced or draft) and not (phases.keys() & {"clarify", "ready"} or draft.get("steps"))
    opened = {k for k, e in phases.items() if e.get("reason") != OVER_LIMIT} & {"draft", "clarify", "ready"}
    return {"forced": upgraded, "always": any(e.get("always") for e in forced), "chosen": not forced and bool(opened),
            "clarify": "clarify" in phases, "ready": "ready" in phases,
            "supported": (phases.get("ready") or {}).get("supported"),
            "undrafted": str(draft.get("reason") or draft.get("status") or "kayıt yok") if undrafted else None,
            "budget": (phases.get("budget") or {}).get("reason"),
            "budget_stop": (phases.get("budget_stop") or {}).get("reason"),
            "goal_met": (phases.get("budget_stop") or {}).get("goal_met") is True,
            "executed": cut.get("executed"), "remaining": cut.get("remaining"),
            "turn_results": _results(phases.get("review") or {}, cut),
            "revise_ignored": (phases.get("review") or {}).get("decision") == "revise_ignored"}


def _results(review: dict, cut: dict) -> str | None:
    """Bütçe doluyken yapılan gözden geçirmenin kodu; öyle bir gözden geçirme yoksa None. Kodu olmayan kayıt (KDT3
    öncesi) ya da tanınmayan kod `UNKNOWN`: bütçe adımdan sonra kesildiyse ondan önce gözden geçirme yapılmıştır; süre
    ve jeton onun içinde de dolabilir, kodsuz sayılmaz."""
    if (code := review.get("turn_results")) is not None:
        return code if code in RESULTS else UNKNOWN
    stopped = cut.get("reason") if cut.get("phase") == "budget_stop" else None
    return UNKNOWN if review.get("decision") == "revise_ignored" or _cut_after_review(
        cut.get("reason"), stopped, cut.get("executed")) else None


def _cut_after_review(budget: str | None, stopped: str | None, executed: int | None) -> bool:
    return bool(stopped or (budget and executed and budget not in SPENT_BY_REVIEW))


def review_code(log: dict) -> str | None:
    """Saklanan kararlardan kod; alanı olmayan eski kayıtta (KDT3 öncesi) `UNKNOWN`, aynı kuralla."""
    if "turn_results" in log:
        return log["turn_results"]
    return UNKNOWN if _cut_after_review(log["budget"], log["budget_stop"], log["executed"]) else None


# --- rapor ---

def _share(rows: Sequence[dict], ok: str) -> str:
    return f"{sum(r[ok] is True for r in rows)}/{len(rows)}" if rows else "—"


def _names(rows: Sequence[dict]) -> str:
    return ", ".join(f"{r['id']} ({r['rep']}. tekrar, {r['answer_id']})" for r in rows) or "yok"


def _reasons(rows: Sequence[dict], key: str) -> str:
    found = Counter(r["plan_log"][key] for r in rows if r["plan_log"].get(key))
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
    out += ["", summary, *_ends(forced, ok), *_empty_ready(rows, ok),
            f"Bütçe nedeni: {_reasons(rows, 'budget')}. Bütçe dolu + `stop`: {_reasons(rows, 'budget_stop')}."]
    earlier = sum(r["plan_log"]["earlier_clarify"] for r in rows)
    if earlier:
        out.append(f"Önceki bir turu soruyla biten koşu: {earlier} (yukarıda sayılmadı).")
    silent = sum(bool(r.get(clarified)) and not r["plan_log"]["clarify"] and not r["plan_log"]["earlier_clarify"]
                 for r in rows)
    if silent:
        out.append(f"**UYARI: {silent} koşuda soru adımı var, plan kaydı yok** (`{PLAN_EVENT}` adı ya da alanları "
                   "değişti mi; bu tablo eksik).")
    out += _reviews(rows, group)
    out += ["", f"Soruyla biten: {_names([r for r in rows if r['plan_log']['clarify']])}.",
            f"`ready` ile bitip kalan: {_names([r for r in rows if r['plan_log']['ready'] and r[ok] is not True])}.",
            "", "Elle okunacak (bütçe doldu, model `stop` dedi, adım kaldı, bütçe notu çıkmadı):"]
    return out + ([_halted(r) for r in stopped] or ["- yok"])


def _reviews(rows: Sequence[dict], group: Sequence[str]) -> list[str]:
    """Bütçe doluyken yapılan gözden geçirme (payda): turun sonuçları gitti mi, uygulanmayan "değiştir" (KDT3)."""
    full = [{**r, "plan_log": {**r["plan_log"], "turn_results": code}} for r in rows
            if (code := review_code(r["plan_log"]))]
    if not full:
        return ["", "Bütçe doluyken gözden geçirme: 0 koşu."]
    out = ["", "Bütçe doluyken gözden geçirme: turun araç sonuçları gözden geçiriciye gitti mi (sunucunun kaydı).", "",
           "| Grup | Gözden geçirme | Gitti | Sığmadı | Sonuç yok | Bilinmiyor | \"Değiştir\" uygulanmadı |",
           "|" + "---|" * 7]
    for name in dict.fromkeys("/".join(str(r[k]) for k in group) for r in full):
        own = [r["plan_log"] for r in full if "/".join(str(r[k]) for k in group) == name]
        found = Counter(p["turn_results"] for p in own)
        ignored = sum(p["revise_ignored"] for p in own) if all("revise_ignored" in p for p in own) else "—"
        out.append(f"| {name} | {len(own)} | {' | '.join(str(found[k]) for k in (*RESULTS, UNKNOWN))} | {ignored} |")
    if unknown := sum(r["plan_log"]["turn_results"] == UNKNOWN for r in full):
        out += ["", f"**UYARI: {unknown} gözden geçirmede kod yok** (ölçülen ürün KDT3'ten eski ya da kayıt değişti)."]
    noted = [r for r in full if r["plan_log"]["budget"]]
    return [*out, "", f"\"Bir kısmı kaldı\" notu çıkanda kod: {_reasons(noted, 'turn_results')}.",
            f"\"Değiştir\" uygulanmayan, not doğru mu elle okunacak: "
            f"{_names([r for r in full if r['plan_log'].get('revise_ignored')])}."]


def _ends(forced: Sequence[dict], ok: str) -> list[str]:
    """Zorunlu yükseltmenin sonu ve o sonla geçen koşu; "plan çıkmadı" (ne plan, ne soru, ne `ready`) taslağın
    durumuyla. KDT öncesi saklanan kayıtta alan yok: ayrım yazılmaz."""
    if not forced:
        return []
    if any("undrafted" not in r["plan_log"] for r in forced):
        return ["Yükseltmenin sonu: ölçülemedi (cevaplar bu ayrımdan önce saklandı)."]
    ends: dict[str, list[dict]] = {"clarify": [], "ready": [], "undrafted": [], "opened": []}
    for r in forced:
        ends[next((k for k in ("clarify", "ready", "undrafted") if r["plan_log"][k]), "opened")].append(r)
    asked, ready, none, opened = ends.values()
    return [f"Yükseltmenin sonu (koşu, geçen): plan açıldı {len(opened)}, {_share(opened, ok)}; soruyla bitti "
            f"{len(asked)}, {_share(asked, ok)}; `ready` {len(ready)}, {_share(ready, ok)}; plan çıkmadı {len(none)}, "
            f"{_share(none, ok)} (taslağın durumu: {_reasons(none, 'undrafted')}).",
            f"Plan çıkmayan: {_names(none)}."]


def _empty_ready(rows: Sequence[dict], ok: str) -> list[str]:
    """Boş aramayla `ready`: soru grubu başına koşu ve geçen, koşuların adı. Cevabı eldeki soruda yanlış erken
    bitirmedir, hepsi elle okunur (KDT › Doğrulama)."""
    ready = [r for r in rows if r["plan_log"]["ready"]]
    if any("supported" not in r["plan_log"] for r in ready):
        return ["Boş aramayla `ready`: ölçülemedi (cevaplar bu ayrımdan önce saklandı)."]
    empty = [r for r in ready if r["plan_log"]["supported"] == 0]
    if not empty:
        return ["Boş aramayla `ready`: 0 koşu."]
    groups: dict[str, list[dict]] = {}
    for r in empty:
        groups.setdefault(str(r.get("group") or r.get("needs") or r.get("family") or "—"), []).append(r)
    shown = "; ".join(f"{name} {len(own)} koşu, geçen {_share(own, ok)}" for name, own in groups.items())
    return [f"Boş aramayla `ready`: {len(empty)} koşu, geçen {_share(empty, ok)} ({shown}).",
            f"Boş aramayla `ready`, elle okunacak: {_names(empty)}."]


def _halted(r: dict) -> str:
    plan = r["plan_log"]
    said = "dedi" if plan["goal_met"] else "demedi (cevap yapılmayanı söylemeli)"
    return (f"- {_names([r])}: {plan['budget_stop']}, koşan {plan['executed']}, kalan {plan['remaining']}; model "
            f"hedefe ulaşıldı {said}")
