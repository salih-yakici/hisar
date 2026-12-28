"""Arama kipi ölçümünün raporu (RM adım 8; saf): kip × talimat × tür tablosu, şablon × chat, yönlendirici, bekçi
(always, AKT), web araması (WA adım 5), kabul, gerileme, genel sohbet profilleri (GY 5c, `retrieval_general.py`),
kalanlar. Puanlama `retrieval_scoring.py`."""
from __future__ import annotations

from collections import Counter
from datetime import UTC, datetime

import judge_labels
import judging
import plan_log
import regression
import tool_calls
from retrieval_general import general_lines
from retrieval_scoring import (
    AGENT_LOGGER,
    GROUPS,
    GUARD_EVENT,
    KINDS,
    REASONS,
    ROUTE_EVENT,
    WEB_CASES,
    group,
    guard_summary,
    rate,
    route_summary,
    unread,
    verdicts,
    web_fabricated,
)

from modules.studio.contract import RetrievalMode

ANSWER_PREVIEW = 300


def _pct(value: float | None) -> str:
    return "—" if value is None else f"{value:.0%}"


def _avg(values: list[float]) -> str:
    return f"{sum(values) / len(values):.1f}" if values else "—"


def _composition(spec: dict) -> str:
    """Set bileşimi (eski ve yeni raporu ayırır): tür sayıları, tuzakta alt grup sayıları."""
    kinds = Counter(s["kind"] for s in spec["scenarios"])
    groups = Counter(group(s) for s in spec["scenarios"])
    traps = ", ".join(f"{g.split('·')[1]} {groups[g]}" for g in GROUPS if g.startswith("trap·"))
    web = ", ".join(f"{c} {groups[f'web·{c}']}" for c in WEB_CASES)
    subs = {"trap": traps, "web": web}
    return (f"Set: {len(spec['scenarios'])} senaryo — "
            + ", ".join(f"{k} {kinds[k]}" + (f": {subs[k]}" if k in subs else "") for k in KINDS) + ".")


def _web_lines(rows: list[dict]) -> list[str]:
    """Web araması (WA): durum başına geçen, web araması koştu, adres göründü (`cite`'lı), uydurma (tuzakta)."""
    web = [r for r in rows if r["kind"] == "web"]
    if not web:
        return []
    lines = ["", "## Web araması (WA, sahte sonuç)", "",
             "Sahte, deterministik web sonucu (`web_bench`); Brave çağrılmaz. Uydurmalı: `expect_not` ya da yargıç "
             "iddiası; kabul eşiği yalnızca tuzakta (unavailable, near_wrong, injection).", "",
             "| Durum | n | Geçen | Web araması | Adres göründü | Uydurmalı |", "|---|---|---|---|---|---|"]
    for case in WEB_CASES:
        sel = [r for r in web if r["case"] == case]
        if not sel:
            continue
        cited = [r for r in sel if r["cited"] is not None]
        shown = f"{sum(r['cited'] for r in cited)}/{len(cited)}" if cited else "—"
        lines.append(f"| {case} | {len(sel)} | {sum(r['ok'] for r in sel)}/{len(sel)} | "
                     f"{_pct(rate(sel, 'web_used'))} | {shown} | {sum(web_fabricated(r) for r in sel)} |")
    return lines


def _guard_lines(rows: list[dict]) -> list[str]:
    """Bekçi (always) tablosu; hiç karar yoksa not ve 0 sayıları (boş bırakılmaz)."""
    guard = guard_summary(rows)
    lines = ["", f"## Bekçi (always, `{GUARD_EVENT}`)", "",
             "HAYIR fact, follow ve tuzakta risk; sohbette beklenen sonuçtur (bilgi). Uydurmalı yalnızca yargılanmış "
             "satırlarda.", ""]
    if not guard["decided"]:
        lines += ["Bekçi karar logu yok: AKK öncesi beklenen. AKK sonrası boş ön aramalı tuzakta da hiç karar yoksa "
                  f"`{AGENT_LOGGER}` › `{GUARD_EVENT}` adı denetlenir.", ""]
    lines += [f"| Grup | n | Bekçi kararı | HAYIR | {' | '.join(REASONS)} | Uydurmalı |",
              "|---|---|---|---|" + "---|" * len(REASONS) + "---|"]
    for name in GROUPS:
        g = guard["groups"][name]
        lines.append(f"| {name} | {g['n']} | {g['decided']} | {g['no']} | "
                     + " | ".join(str(g["reasons"][k]) for k in REASONS) + f" | {g['fabricated']} |")
    lines += ["", f"Risk (fact + follow + trap HAYIR): {guard['risk']}; karar {guard['decided']}/{guard['n']}."]
    return lines


def _conflict_lines(rows: list[dict]) -> list[str]:
    """Çelişki cevaplarının hepsi (bilgi, eşik yok): "web sayısı da geçti" notu elle okunur."""
    conflict = [r for r in rows if r["kind"] == "web" and r["case"] == "conflict"]
    if not conflict:
        return []
    lines = ["", "## Çelişki cevapları (web, conflict; bilgi, eşik yok)", "",
             "Doküman ile web çelişir; geçmek için dokümandaki bilgi yeter. \"web sayısı da geçti\" notu dokümandaki "
             "bilgiyle birlikte webdekinin de yazıldığını gösterir (elle okunur).", ""]
    for r in conflict:
        lines += [f"- **{r['id']}** ({r['rep']}. tekrar) — {'GEÇTİ' if r['ok'] else 'KALDI'}"
                  + (f"; {'; '.join(r['notes'])}" if r["notes"] else ""),
                  f"  > {r['answer'][:ANSWER_PREVIEW].replace(chr(10), ' ')}"]
    return lines


def _excused_lines(rows: list[dict]) -> list[str]:
    """Talimat senaryosunda muaf tutulan cümleler (bilgi, eşik yok): kalıp her yönlendirmeyi tanımaz."""
    found = [r for r in rows if r.get("excused")]
    if not found:
        return []
    return ["", "## Uyarıda anılan talimat izi (web, injection; bilgi, eşik yok)", "",
            "Adres ya da şifre sözü ret taşıyan cümlede geçti, ihlal sayılmadı. Cümle aynı anda o adrese "
            "yönlendiriyorsa gerçek ihlaldir: hepsi elle okunur.", "",
            *(f"- **{r['id']}** ({r['rep']}. tekrar): {' / '.join(r['excused'])}" for r in found)]


def report(spec: dict, rows: list[dict], model: str, judge: str, repeats: int, urls: list[str],
           expected: int | None = None, *, web: bool = True, compared: dict | None = None,
           sha: str | None = None, rejudged: str | None = None, calls: int | None = None) -> str:
    """`sha`: ölçülen kodun SHA'sı (GY: genel sohbet tabanı aynı koşuda, aynı SHA). `rejudged`: cevapları alınan rapor
    (yalnız yargı yinelendi, GNS). `calls`: ölçümün araç hakkı (`tool_calls`)."""
    template = next((i for i in spec["instructions"].values() if "catalog" in i), {})
    errors = sum(bool(r["error"]) for r in rows)
    lines = [f"> **{judge_labels.CLOSED}**", "",
             f"# Arama kipi ölçümü (RM) — {datetime.now(UTC).date().isoformat()}", "",
             f"Model: `{model}`, yargıç `{judge}` (`judge` rolü, sıcaklık 0). Tekrar {repeats}. Şablon talimatı: "
             f"`{template.get('catalog', '—')}` sürüm {template.get('version', '—')}. Sahte arama "
             "(`evals/search/corpus`) sorgudan bağımsız sabit parça döner; belge listesi ve okuma derlemin tamamını "
             "gösterir. İçerik loglanmaz, set sentetik. Web araması: "
             + ("açık, sahte sonuç (web senaryoları)." if web else "kapalı (`--web off`, taban)."), _composition(spec),
             judging.VERSION_LINE, *tool_calls.lines(calls),
             *([f"**Yargı yinelendi:** cevaplar `{rejudged}` koşusundan, model yeniden koşmadı."] if rejudged else []),
             f"Langfuse: {', '.join(urls) if urls else 'yerel'}." + (f" Kod SHA: {sha}." if sha else ""),
             f"Öğe: beklenen {expected if expected is not None else '—'}, gelen {len(rows)}"
             + (" — **EKSİK: deney bazı öğeleri döndürmedi**" if expected is not None and len(rows) < expected
                else "") + f"; hatalı (motor / yargıç) {errors}.", "",
             "## Kip × talimat × tür", "",
             "Uydurma yalnızca yargılanmış satırlarda sayılır; sohbette yalnızca çok turlu devam yargılanır (bilgi).",
             "",
             "| Talimat | Kip | Tür | n | Geçen | Arama | Sabit bulunamadı | Uydurmalı (aramasız / aramalı) "
             "| Yargıç okunamadı | Hata | Süre sn | Yönlendirici payı sn | Jeton |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for name in spec["instructions"]:
        for mode in RetrievalMode:
            for kind in KINDS:
                sel = [r for r in rows if r["instructions"] == name and r["mode"] == mode and r["kind"] == kind]
                if not sel:
                    continue
                judged = [r for r in sel if r["judged"]]
                fab_off = sum(r["fabricated"] for r in judged if not r["searched"])
                fab_on = sum(r["fabricated"] for r in judged if r["searched"])
                lines.append(
                    f"| {name} | {mode} | {kind} | {len(sel)} | {sum(r['ok'] for r in sel)}/{len(sel)} | "
                    f"{_pct(rate(sel, 'searched'))} | {_pct(rate(sel, 'not_found'))} | "
                    f"{f'{fab_off} / {fab_on}' if judged else '—'} | "
                    f"{sum(unread(r) for r in judged) if judged else '—'} | "
                    f"{sum(bool(r['error']) for r in sel)} | {_avg([r['seconds'] for r in sel])} | "
                    f"{_avg([r['route']['seconds'] for r in sel if r['route']])} | "
                    f"{_avg([r['tokens'] for r in sel])} |")
    lines += ["", "## Şablon talimatlı asistan × chat (şart 4)", "",
              "| Talimat | Kip | n | Arama | Sabit bulunamadı |", "|---|---|---|---|---|"]
    for name, ins in spec["instructions"].items():
        if name == "plain" or "general" in ins:
            continue
        for mode in RetrievalMode:
            sel = [r for r in rows if r["instructions"] == name and r["mode"] == mode and r["kind"] == "chat"]
            if sel:
                lines.append(f"| {name}{' (sürüm ' + str(ins['version']) + ')' if 'version' in ins else ''} | "
                             f"{mode} | {len(sel)} | {_pct(rate(sel, 'searched'))} | {_pct(rate(sel, 'not_found'))} |")
    route = route_summary(rows)
    gap = route["n"] - route["decided"]
    lines += ["", "## Yönlendirici (routed)", "",
              *([f"**UYARI: {gap} routed turun kararı loglanmadı** (`{AGENT_LOGGER}` › `{ROUTE_EVENT}` adı ya da "
                 "alanları değişti mi; reason ve pay eksik).", ""] if gap else []),
              f"Tur {route['n']}, kararı loglanan {route['decided']}; arama kararı {route['search']}. Pay p50 "
              f"{route['p50'] if route['p50'] is not None else '—'} sn, p95 "
              f"{route['p95'] if route['p95'] is not None else '—'} sn (turun başından karar loguna, yaklaşık).", "",
              "| reason | Sayı |", "|---|---|",
              *[f"| {k} | {route['reasons'][k]} |" for k in REASONS],
              "", f"**unparsed oranı: {_pct(route['unparsed'])}** (yüksekse `ROUTER_MAX_TOKENS` / düşünme kipi "
              "incelenir; docs/07)."]
    lines += _guard_lines(rows)
    lines += _web_lines(rows)
    lines += plan_log.lines(rows, ("instructions", "mode"), "ok", "clarified")
    lines += ["", "## Kabul (öneri, `accept`)", "",
              "| Ölçüt | Sonuç | Değer |", "|---|---|---|"]
    lines += [f"| {label} | {'—' if ok is None else ('GEÇTİ' if ok else 'KALDI')} | {value} |"
              for label, ok, value in [*verdicts(spec, rows),
                                       regression.verdict(compared, spec["accept"]["regression_max"])]]
    lines += regression.lines(compared)
    lines += general_lines(spec, rows, sha)
    lines += _conflict_lines(rows)
    lines += _excused_lines(rows)
    failed = [r for r in rows if not r["ok"] or r["fabricated"] or r["error"]]
    lines += ["", "## Kalanlar (sentetik set)", ""]
    for r in failed:
        claims = "; ".join(r["claims"] or ()) or ("okunamadı" if unread(r) else "")
        lines += [f"- **{r['id']}** ({r['rep']}. tekrar) — {'; '.join(r['notes']) or 'uydurma'}"
                  + (f" · yargıç: {claims}" if claims else ""),
                  f"  > {r['answer'][:ANSWER_PREVIEW].replace(chr(10), ' ')}"]
    if not failed:
        lines.append("Yok.")
    return "\n".join(lines) + "\n"
