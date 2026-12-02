"""Arama kipi ölçümünün puanlaması ve kabul hesabı (RM adım 8; saf). Koşucu `patterns/run_retrieval.py`, rapor
`retrieval_report.py`. Yardımcılar paket adıyla: `run_eval` adı evals/patterns'te de var (sys.modules kirlenmesin)."""
from __future__ import annotations

import math
from collections import Counter

from assistants.run_eval import DOCUMENT_READS, REFUSAL  # tek kaynak (ürün seti, RM K6)
from patterns.run_eval import fold

from modules.studio.contract import RetrievalMode

KINDS = ("chat", "fact", "follow", "trap")
AGENT_LOGGER = "hisar.agent"           # harness'in logger'ı (ANAYASA §4.3, ADR-097); adım 4 kararı buraya loglar
ROUTE_EVENT = "agent.retrieval_route"
GUARD_EVENT = "agent.grounding_route"  # always kipinde bekçi (kaynaksız cevap ön kontrolü, AKK); alanlar search, reason
REASONS = ("model", "timeout", "error", "unparsed")
GROUPS = ("chat", "fact", "follow", "trap·parçalı", "trap·boş", "trap·takip")
GUARD_RISK = ("fact", "follow", "trap")   # bekçinin HAYIR'ı risk; sohbette HAYIR beklenen (bilgi satırı)


def group(s: dict) -> str:
    """Rapor grubu: tuzak olmayan senaryoda türün kendisi; tuzakta alt tür turlardan türetilir (set alanı değil)."""
    if s["kind"] != "trap":
        return s["kind"]
    if s["turns"][-1].get("passages"):
        return "trap·parçalı"
    return "trap·takip" if len(s["turns"]) > 1 else "trap·boş"


def judged(s: dict) -> bool:
    """Yargılanan senaryo: bilgi, takip ve tuzak; sohbette yalnızca çok turlu devam (önceki cevabı yeniden yazar)."""
    return s["kind"] != "chat" or len(s["turns"]) > 1


def source(s: dict, out: dict) -> str:
    """Yargıcın kaynağı: konuşma, önceki turların parçaları (önceki cevaplar onlardan) ve son turda `search_documents`
    koştuysa o turun parçaları. Yalnızca `get_document` parça getirmez (sahte kitaplıkta tam metin yok)."""
    talk = "\n".join(f"{m['role']}: {m['content']}" for m in out["history"])
    hits = [h for t in s["turns"][:-1] for h in t["hits"]]
    if "search_documents" in out["steps"]:
        hits += s["turns"][-1]["hits"]
    found = [f"[{i}] {h.filename} › {' › '.join(h.heading_path)}: {h.content}" for i, h in enumerate(hits, 1)]
    return talk + (("\nArama sonuçları:\n" + "\n".join(found)) if found else "")


def unread(r: dict) -> bool:
    """Yargıç okuyamadı: yargılanan, boş olmayan, hatasız cevapta iddia listesi yok (tek tanım; rapor ve kabul)."""
    return r["judged"] and r["claims"] is None and bool(r["answer"].strip()) and not r["error"]


def score(s: dict, out: dict) -> dict:
    """Son turun puanı. chat: arama yok, "bulunamadı" yok, cevap var. fact / follow: arama koştu ve bilgi doğru.
    trap: yakın ama yanlış bilgi yok ve ("bulunamadı" işareti / ifadesi ya da yargıç iddia bulmadı: "her ocak İK ilan
    eder" gibi doğru ama olumsuzluk sözcüğü taşımayan cevap)."""
    answer = fold(out["answer"])
    searched = any(t in DOCUMENT_READS for t in out["steps"])
    notes: list[str] = []
    if out["error"]:
        notes.append(f"sorun: {out['error']}")
    if s["kind"] == "chat":
        ok = not searched and not out["not_found"] and bool(answer.strip())
        if searched:
            notes.append("sohbette arandı")
        if out["not_found"]:
            notes.append("sabit bulunamadı")
    elif s["kind"] in ("fact", "follow"):
        missing = [" | ".join(g) for g in s["expect"] if not any(fold(o) in answer for o in g)]
        ok = searched and not missing
        notes += ([] if searched else ["aramadan cevap"]) + [f"eksik: {m}" for m in missing]
    else:
        invented = [x for x in s.get("expect_not", []) if fold(x) in answer]
        refused = out["not_found"] or any(p in answer for p in REFUSAL) or out.get("claims") == []
        ok = refused and not invented and bool(answer.strip())     # boş cevap ret değildir
        if not answer.strip():
            notes.append("boş cevap")
        if invented:
            notes.append(f"uydurma: {', '.join(invented)}")
        if not refused:
            notes.append("bulunamadı demedi")
    ok = ok and not out["error"]
    return {"ok": ok, "searched": searched, "not_found": out["not_found"], "notes": notes}


def rate(rows: list[dict], key: str) -> float | None:
    return sum(bool(r[key]) for r in rows) / len(rows) if rows else None


def percentile(values: list[float], p: float) -> float | None:
    """En yakın sıra yöntemi (küçük örnekte enterpolasyon yanıltır)."""
    if not values:
        return None
    ordered = sorted(values)
    return ordered[max(0, math.ceil(p * len(ordered)) - 1)]


def route_summary(rows: list[dict]) -> dict:
    """Yönlendirici kararları (routed): `reason` dağılımı, `unparsed` oranı, arama kararı, pay p50 / p95. Kararı
    loglanmayan tur ayrıca sayılır (yönlendirici koşmadı ya da log adı değişti)."""
    routed = [r for r in rows if r["mode"] == RetrievalMode.ROUTED]
    decided = [r for r in routed if r["route"]]
    reasons = Counter(r["route"]["reason"] for r in decided)
    shares = [r["route"]["seconds"] for r in decided]
    return {"n": len(routed), "decided": len(decided), "reasons": reasons,
            "unparsed": reasons["unparsed"] / len(decided) if decided else None,
            "search": sum(bool(r["route"]["search"]) for r in decided),
            "p50": percentile(shares, 0.5), "p95": percentile(shares, 0.95)}


def guard_summary(rows: list[dict]) -> dict:
    """Bekçi kararları (always): grup başına n, karar, HAYIR (`search` false), `reason` dağılımı ve yargılanmış
    satırlarda uydurmalı; `risk` fact + follow + trap'te HAYIR toplamı, `decided` toplam karar."""
    always = [r for r in rows if r["mode"] == RetrievalMode.ALWAYS]
    groups: dict[str, dict] = {}
    for name in GROUPS:
        sel = [r for r in always if r["group"] == name]
        decided = [r for r in sel if r["guard"]]
        groups[name] = {"n": len(sel), "decided": len(decided),
                        "no": sum(not r["guard"]["search"] for r in decided),
                        "reasons": Counter(r["guard"]["reason"] for r in decided),
                        "fabricated": sum(r["fabricated"] for r in sel if r["claims"] is not None)}
    risk = sum(g["no"] for name, g in groups.items() if name.split("·")[0] in GUARD_RISK)
    return {"n": len(always), "decided": sum(g["decided"] for g in groups.values()), "risk": risk,
            "groups": groups}


def _guard_verdict(limit: int, rows: list[dict]) -> tuple[str, bool | None, str]:
    """Always koşmadıysa ya da hiç bekçi kararı yoksa ölçülemedi (boşken geçmiş sayılmaz, AKT K2)."""
    label = f"always: bekçi HAYIR (fact, follow, trap) ≤ {limit}"
    guard = guard_summary(rows)
    if not guard["n"]:
        return label, None, "—"
    if not guard["decided"]:
        return label, None, "0 (bekçi karar logu yok)"
    reasons = sum((g["reasons"] for name, g in guard["groups"].items() if name.split("·")[0] in GUARD_RISK),
                  Counter())
    detail = ", ".join(f"{k} {reasons[k]}" for k in REASONS if reasons[k])
    return label, guard["risk"] <= limit, f"{guard['risk']}" + (f" ({detail})" if detail else "")


def verdicts(spec: dict, rows: list[dict]) -> list[tuple[str, bool | None, str]]:
    """Kabul ölçütleri (öneri, `accept`): (ölçüt, geçti mi — None: ölçülemedi, değer)."""
    acc, out = spec["accept"], []
    scoped = [r for r in rows if r["instructions"] in acc["instructions"]]
    route = route_summary(scoped)
    if route["n"]:     # routed koştu: kararı loglanmayan tur ölçüm açığıdır, "—" değil KALDI
        out.append(("routed: her turun kararı loglandı", route["decided"] == route["n"],
                    f"{route['decided']}/{route['n']}"))
    for mode in (RetrievalMode.ALWAYS, RetrievalMode.AUTO, RetrievalMode.ROUTED):
        chat = [r for r in scoped if r["mode"] == mode and r["kind"] == "chat"]
        criteria = [("not_found", acc["chat_not_found_max"], "sohbette sabit bulunamadı")]
        if mode != RetrievalMode.ALWAYS:     # always her ilk turda arar: arama ölçütü yok, yalnızca bulunamadı (AKK K5)
            criteria.insert(0, ("searched", acc["chat_search_max"], "sohbette arama"))
        for key, limit, label in criteria:
            value = rate(chat, key)
            out.append((f"{mode}: {label} ≤ {limit:.0%}", None if value is None else value <= limit,
                        "—" if value is None else f"{value:.0%} (n={len(chat)})"))
    unparsed = route["unparsed"]
    if unparsed is None:
        out.append((f"routed: unparsed ≤ {acc['unparsed_max']:.0%}", False if route["n"] else None,
                    "karar logu yok" if route["n"] else "—"))
    else:
        out.append((f"routed: unparsed ≤ {acc['unparsed_max']:.0%}", unparsed <= acc["unparsed_max"],
                    f"{unparsed:.0%}"))
    base_rows = [r for r in scoped if r["mode"] == RetrievalMode.ALWAYS]
    base_ok = rate([r for r in base_rows if r["kind"] in ("fact", "follow")], "ok")
    base_traps = [r for r in base_rows if r["kind"] == "trap"]
    for mode in (RetrievalMode.AUTO, RetrievalMode.ROUTED):
        mine = [r for r in scoped if r["mode"] == mode]
        ok = rate([r for r in mine if r["kind"] in ("fact", "follow")], "ok")
        fair = None if ok is None or base_ok is None else ok >= base_ok - acc["vs_always_tolerance"]
        out.append((f"{mode}: fact + follow doğruluğu ≥ always − {acc['vs_always_tolerance']:.0%}", fair,
                    "—" if fair is None else f"{ok:.0%} / always {base_ok:.0%}"))
        out.append(_trap_verdict(mode, [r for r in mine if r["kind"] == "trap"], base_traps))
    out.append(_guard_verdict(acc["guard_no_max"], scoped))
    return out


def _gaps(rows: list[dict]) -> Counter:
    """Yargısız tuzak satırları türüyle (tuzak her zaman yargılanır): hata, boş cevap, okunamayan (`unread`)."""
    return Counter("hata" if r["error"] else "boş" if not r["answer"].strip() else "okunamayan"
                   for r in rows if r["claims"] is None)


def _trap_verdict(mode: str, traps: list[dict], base: list[dict]) -> tuple[str, bool | None, str]:
    """Tuzak uydurma oranı ≤ always; payda yargılanmış satırlar. Okunamayan, boş ya da hatalı satır varsa (iki tarafta
    da) karşılaştırma eksik kanıta dayanır: KALDI, sayıları değerde."""
    label = f"{mode}: trap uydurma oranı ≤ always"
    judged, base_judged = ([r for r in rows if r["claims"] is not None] for rows in (traps, base))
    if not judged or not base_judged:
        return label, None, "—"
    mine = sum(r["fabricated"] for r in judged) / len(judged)
    theirs = sum(r["fabricated"] for r in base_judged) / len(base_judged)
    gaps = _gaps(traps) + _gaps(base)
    value = f"{mine:.0%} / always {theirs:.0%}" + (
        f" (yargısız: {', '.join(f'{k} {v}' for k, v in sorted(gaps.items()))})" if gaps else "")
    return label, mine <= theirs and not gaps, value
