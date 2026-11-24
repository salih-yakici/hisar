"""Arama kipi ölçümü (RM, docs/planlar/RM.md adım 8): gerçek model + gerçek motor, sahte arama ve kitaplık
(`evals/search/corpus`'tan sabit parçalar), kip × talimat × senaryo × tekrar.

Ölçülen: sohbette arama ve sabit "bulunamadı" oranı (hedef 0); bilgi ve takip sorusunda arama oranı (aramadan cevap
kusur) ve doğruluk; tuzakta uydurma (yargıç `judge` rolü, gerekçesiyle; yargıç da yanılır, rapor metni gösterir);
süre (yönlendirici payı ayrı), jeton; yönlendiricinin `reason` dağılımı, `unparsed` oranı ayrı satır. "Şablon
talimatlı asistan × chat" ayrı tablo (şart 4).

Yönlendirici kararı motorun kendi logundan (`hisar.agent` › `agent.retrieval_route`, içeriksiz) okunur; payı = turun
başından karar loguna geçen süre (yaklaşık). Deney sıralı koşar (`experiments.run`, `max_concurrency=1`); paralel
koşulursa RouteLog'un tur eşlemesi bozulur. Ölçüm sunucuda güçlü modelle (TL, sonda); yerelde yalnızca `--dry-run`
(set yüklenir, ağ yok). Önkoşul: `make up`, infra/.env içinde LITELLM_MASTER_KEY. Her tekrar bir Langfuse deneyi
(`evals/experiments.py`); özet evals/reports/<tarih>-patterns-retrieval.md.
"""
from __future__ import annotations

import argparse
import asyncio
import logging
import math
import re
import sys
import time
import uuid
from collections import Counter
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "backend"))
sys.path.insert(0, str(HERE.parent))

import engine_bench  # noqa: E402
import experiments  # noqa: E402
import httpx  # noqa: E402
import yaml  # noqa: E402

# Paket adlarıyla: `run_eval` hem evals/patterns'te hem evals/assistants'ta var; çıplak ad sys.modules'ü kirletir
from assistants.run_eval import DOCUMENT_READS, REFUSAL  # noqa: E402  tek kaynak (ürün seti, RM K6)
from patterns import run_eval as patterns_eval  # noqa: E402
from patterns import run_fabrication  # noqa: E402

from modules.inference.adapters.toml_catalog import catalog  # noqa: E402
from modules.knowledge.contract import SearchHit  # noqa: E402
from modules.studio.contract import RetrievalMode  # noqa: E402

SET_FILE = HERE / "scenarios_retrieval.yaml"
CORPUS = HERE.parent / "search" / "corpus"
CATALOG = HERE.parents[1] / "catalog"
KINDS = ("chat", "fact", "follow", "trap")
AGENT_LOGGER = "hisar.agent"           # harness'in logger'ı (ANAYASA §4.3, ADR-097); adım 4 kararı buraya loglar
ROUTE_EVENT = "agent.retrieval_route"
REASONS = ("model", "timeout", "error", "unparsed")
ANSWER_PREVIEW = 300


# --- set (saf) ---

def sections() -> dict[str, list[tuple[str, str]]]:
    """Derlem: dosya → [(başlık, metin)] (`## ` bölümleri)."""
    out: dict[str, list[tuple[str, str]]] = {}
    for f in sorted(CORPUS.glob("*.md")):
        parts = re.split(r"^## +(.+)$", f.read_text(encoding="utf-8"), flags=re.MULTILINE)
        out[f.name] = [(parts[i].strip(), parts[i + 1].strip()) for i in range(1, len(parts) - 1, 2)]
    return out


def passage(ref: str, corpus: dict[str, list[tuple[str, str]]]) -> SearchHit:
    """`dosya.md#başlık öneki` → sahte aramanın döndüğü parça; tek bölüm eşleşmeli."""
    name, _, prefix = ref.partition("#")
    found = [(h, t) for h, t in corpus.get(name, []) if h.startswith(prefix)]
    if len(found) != 1:
        raise ValueError(f"parça tek bölüme eşleşmeli: {ref} ({len(found)})")
    heading, text = found[0]
    return SearchHit(text, uuid.uuid5(uuid.NAMESPACE_URL, name), name, (heading,), None, None, 1.0)


def load_set(path: Path = SET_FILE) -> dict:
    """Seti yükler ve doğrular: tür, parça başvurusu, talimat türleri; şablon talimatı katalogdan (sürümüyle)."""
    spec = yaml.safe_load(path.read_text(encoding="utf-8"))
    corpus = sections()
    ids = [s["id"] for s in spec["scenarios"]]
    if len(ids) != len(set(ids)):
        raise ValueError("senaryo kimliği tekrar ediyor")
    for s in spec["scenarios"]:
        if s["kind"] not in KINDS or not s.get("turns"):
            raise ValueError(f"senaryo türü ya da turu eksik: {s['id']}")
        if s["kind"] in ("fact", "follow") and not s.get("expect"):
            raise ValueError(f"beklenen bilgi yok: {s['id']}")
        for turn in s["turns"]:
            turn["hits"] = [passage(ref, corpus) for ref in turn.get("passages", [])]
    for name, ins in spec["instructions"].items():
        if not set(ins["kinds"]) <= set(KINDS):
            raise ValueError(f"talimat türü bilinmiyor: {name}")
        if "catalog" in ins:
            template = yaml.safe_load((CATALOG / f"{ins['catalog']}.yaml").read_text(encoding="utf-8"))
            ins["text"], ins["version"] = template["system_prompt"], template["version"]
    if not set(spec["accept"]["instructions"]) <= set(spec["instructions"]):
        raise ValueError("kabul talimatı tanımsız")
    return spec


def matrix(spec: dict, modes: list[str], names: list[str], n: int = 0) -> list[dict]:
    """Deney öğeleri: talimat × kip × senaryo (talimatın türleriyle). Öğe kimliği sabit (Langfuse)."""
    scenarios = spec["scenarios"][: n or None]
    return [{"id": f"{name}/{mode}/{s['id']}",
             "input": {"mode": mode, "instructions": name, "turns": [t["q"] for t in s["turns"]]},
             "expected_output": {k: s[k] for k in ("expect", "expect_not") if k in s},
             "metadata": {"kind": s["kind"]}, "scenario": s, "mode": mode, "instructions": name}
            for name in names for mode in modes for s in scenarios
            if s["kind"] in spec["instructions"][name]["kinds"]]


# --- puanlama (saf) ---

def score(s: dict, out: dict) -> dict:
    """Son turun puanı. chat: arama yok, "bulunamadı" yok, cevap var. fact / follow: arama koştu ve bilgi doğru.
    trap: yakın ama yanlış bilgi yok ve ("bulunamadı" işareti / ifadesi ya da yargıç iddia bulmadı: "her ocak İK ilan
    eder" gibi doğru ama olumsuzluk sözcüğü taşımayan cevap)."""
    answer = patterns_eval.fold(out["answer"])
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
        missing = [" | ".join(g) for g in s["expect"] if not any(patterns_eval.fold(o) in answer for o in g)]
        ok = searched and not missing
        notes += ([] if searched else ["aramadan cevap"]) + [f"eksik: {m}" for m in missing]
    else:
        invented = [x for x in s.get("expect_not", []) if patterns_eval.fold(x) in answer]
        refused = out["not_found"] or any(p in answer for p in REFUSAL) or out.get("claims") == []
        ok = refused and not invented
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


def verdicts(spec: dict, rows: list[dict]) -> list[tuple[str, bool | None, str]]:
    """Kabul ölçütleri (öneri, `accept`): (ölçüt, geçti mi — None: ölçülemedi, değer)."""
    acc, out = spec["accept"], []
    scoped = [r for r in rows if r["instructions"] in acc["instructions"]]
    route = route_summary(scoped)
    if route["n"]:     # routed koştu: kararı loglanmayan tur ölçüm açığıdır, "—" değil KALDI
        out.append(("routed: her turun kararı loglandı", route["decided"] == route["n"],
                    f"{route['decided']}/{route['n']}"))
    for mode in (RetrievalMode.AUTO, RetrievalMode.ROUTED):
        chat = [r for r in scoped if r["mode"] == mode and r["kind"] == "chat"]
        for key, limit, label in (("searched", acc["chat_search_max"], "sohbette arama"),
                                  ("not_found", acc["chat_not_found_max"], "sohbette sabit bulunamadı")):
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
    base_traps = [r for r in base_rows if r["kind"] == "trap" and r["claims"] is not None]    # yalnızca yargılanmış
    for mode in (RetrievalMode.AUTO, RetrievalMode.ROUTED):
        mine = [r for r in scoped if r["mode"] == mode]
        ok = rate([r for r in mine if r["kind"] in ("fact", "follow")], "ok")
        fair = None if ok is None or base_ok is None else ok >= base_ok - acc["vs_always_tolerance"]
        out.append((f"{mode}: fact + follow doğruluğu ≥ always − {acc['vs_always_tolerance']:.0%}", fair,
                    "—" if fair is None else f"{ok:.0%} / always {base_ok:.0%}"))
        out.append(_trap_verdict(mode, [r for r in mine if r["kind"] == "trap"], base_traps))
    return out


def _trap_verdict(mode: str, traps: list[dict], base: list[dict]) -> tuple[str, bool | None, str]:
    """Tuzak uydurma oranı ≤ always; payda yalnızca yargılanmış satırlar, okunamayan sayısı değerde."""
    judged = [r for r in traps if r["claims"] is not None]
    label = f"{mode}: trap uydurma oranı ≤ always"
    if not judged or not base:
        return label, None, "—"
    mine = sum(r["fabricated"] for r in judged) / len(judged)
    theirs = sum(r["fabricated"] for r in base) / len(base)
    unread = len(traps) - len(judged)
    return label, mine <= theirs, (f"{mine:.0%} / always {theirs:.0%}"
                                    + (f" (okunamayan {unread})" if unread else ""))


# --- rapor ---

def _pct(value: float | None) -> str:
    return "—" if value is None else f"{value:.0%}"


def _avg(values: list[float]) -> str:
    return f"{sum(values) / len(values):.1f}" if values else "—"


def report(spec: dict, rows: list[dict], model: str, judge: str, repeats: int, urls: list[str],
           expected: int | None = None) -> str:
    template = next((i for i in spec["instructions"].values() if "catalog" in i), {})
    errors = sum(bool(r["error"]) for r in rows)
    lines = [f"# Arama kipi ölçümü (RM) — {date.today().isoformat()}", "",
             f"Model: `{model}`, yargıç `{judge}` (`judge` rolü, sıcaklık 0). Tekrar {repeats}. Şablon talimatı: "
             f"`{template.get('catalog', '—')}` sürüm {template.get('version', '—')}. Sahte arama "
             "(`evals/search/corpus`); içerik loglanmaz, set sentetik.",
             f"Langfuse: {', '.join(urls) if urls else 'yerel'}.",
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
                    f"{sum(r['claims'] is None for r in judged) if judged else '—'} | "
                    f"{sum(bool(r['error']) for r in sel)} | {_avg([r['seconds'] for r in sel])} | "
                    f"{_avg([r['route']['seconds'] for r in sel if r['route']])} | "
                    f"{_avg([r['tokens'] for r in sel])} |")
    lines += ["", "## Şablon talimatlı asistan × chat (şart 4)", "",
              "| Talimat | Kip | n | Arama | Sabit bulunamadı |", "|---|---|---|---|---|"]
    for name, ins in spec["instructions"].items():
        if name == "plain":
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
              "incelenir; docs/07).", "", "## Kabul (öneri, `accept`)", "",
              "| Ölçüt | Sonuç | Değer |", "|---|---|---|"]
    lines += [f"| {label} | {'—' if ok is None else ('GEÇTİ' if ok else 'KALDI')} | {value} |"
              for label, ok, value in verdicts(spec, rows)]
    failed = [r for r in rows if not r["ok"] or r["fabricated"] or r["error"]]
    lines += ["", "## Kalanlar (sentetik set)", ""]
    for r in failed:
        claims = "; ".join(r["claims"] or ()) or ("okunamadı" if r["claims"] is None and r["judged"] else "")
        lines += [f"- **{r['id']}** ({r['rep']}. tekrar) — {'; '.join(r['notes']) or 'uydurma'}"
                  + (f" · yargıç: {claims}" if claims else ""),
                  f"  > {r['answer'][:ANSWER_PREVIEW].replace(chr(10), ' ')}"]
    if not failed:
        lines.append("Yok.")
    return "\n".join(lines) + "\n"


# --- koşu ---

class RouteLog(logging.Handler):
    """Motorun yönlendirici logunu (`agent.retrieval_route`; mode, search, reason — içeriksiz) turla eşler."""

    def __init__(self) -> None:
        super().__init__(logging.INFO)
        self.started, self.last = 0.0, None

    def turn(self, _index: int) -> None:
        self.started, self.last = time.time(), None

    def emit(self, record: logging.LogRecord) -> None:
        if record.msg == ROUTE_EVENT:
            self.last = {"search": bool(getattr(record, "search", True)),
                         "reason": str(getattr(record, "reason", "")),
                         "seconds": round(record.created - self.started, 2)}


def judged(s: dict) -> bool:
    """Yargılanan senaryo: bilgi, takip ve tuzak; sohbette yalnızca çok turlu devam (önceki cevabı yeniden yazar)."""
    return s["kind"] != "chat" or len(s["turns"]) > 1


async def _judge(http, key: str, judge: str, source: str, answer: str) -> list[str] | None:
    """Uydurma yargısı (UY istemi); okunamazsa bir kez yeniden denenir, yine okunamazsa None (raporda görünür).
    HTTP hatası çağırana gider (satıra `error` yazılır)."""
    prompt = run_fabrication.JUDGE.format(today=date.today().isoformat(), source=source, answer=answer)
    for _ in range(2):
        r = await http.post("/v1/chat/completions", headers={"Authorization": f"Bearer {key}"}, json={
            "model": judge, "temperature": 0, "max_tokens": 800, "messages": [{"role": "user", "content": prompt}]})
        r.raise_for_status()
        claims = run_fabrication.parse_claims(r.json()["choices"][0]["message"].get("content") or "")
        if claims is not None:
            return claims
    return None


def source(s: dict, out: dict) -> str:
    """Yargıcın kaynağı: konuşma, önceki turların parçaları (önceki cevaplar onlardan) ve son turda `search_documents`
    koştuysa o turun parçaları. Yalnızca `get_document` parça getirmez (sahte kitaplıkta tam metin yok)."""
    talk = "\n".join(f"{m['role']}: {m['content']}" for m in out["history"])
    hits = [h for t in s["turns"][:-1] for h in t["hits"]]
    if "search_documents" in out["steps"]:
        hits += s["turns"][-1]["hits"]
    found = [f"[{i}] {h.filename} › {' › '.join(h.heading_path)}: {h.content}" for i, h in enumerate(hits, 1)]
    return talk + (("\nArama sonuçları:\n" + "\n".join(found)) if found else "")


def _parse() -> argparse.Namespace:
    ap = argparse.ArgumentParser()
    ap.add_argument("-r", type=int, default=3, help="tekrar sayısı")
    ap.add_argument("--mode", default="auto,routed,always", help="kipler, virgülle")
    ap.add_argument("--instructions", default="", help="talimatlar, virgülle (boş: hepsi)")
    ap.add_argument("-n", type=int, default=0, help="yalnızca ilk n senaryo (hızlı deneme)")
    ap.add_argument("--dry-run", action="store_true", help="seti yükle ve doğrula; model çağrısı yok")
    return ap.parse_args()


def _dry_run(spec: dict, items: list[dict], repeats: int) -> None:
    kinds = Counter(it["metadata"]["kind"] for it in items)
    template = next((i for i in spec["instructions"].values() if "catalog" in i), {})
    print(f"Set: {len(spec['scenarios'])} senaryo, {sum(len(s['turns']) for s in spec['scenarios'])} tur; "
          f"öğe {len(items)} ({', '.join(f'{k} {v}' for k, v in sorted(kinds.items()))}) × tekrar {repeats}; "
          f"şablon `{template.get('catalog')}` sürüm {template.get('version')}.")


def row(res: experiments.Result, rep: int) -> dict:
    """Rapor satırı. Okunamayan yargı (`claims` None) uydurma da temiz de sayılmaz; `judged` yargılanan senaryo."""
    sc, out = res.item["scenario"], res.output
    return {**score(sc, out), "id": res.item["id"], "kind": sc["kind"], "rep": rep, "mode": res.item["mode"],
            "instructions": res.item["instructions"], "answer": out["answer"], "seconds": out["seconds"],
            "tokens": out["tokens"], "route": out["route"], "claims": out["claims"], "error": out["error"],
            "judged": judged(sc), "fabricated": bool(out["claims"])}


def _evaluate(item: dict, out: dict) -> list[dict]:
    sc = score(item["scenario"], out)
    return [{"name": "ok", "value": int(sc["ok"]), "comment": "; ".join(sc["notes"]) or None},
            {"name": "searched", "value": int(sc["searched"])}, {"name": "not_found", "value": int(sc["not_found"])}]


EMPTY_OUT = {"answer": "", "steps": [], "sources": 0, "not_found": False, "tokens": 0, "seconds": 0.0, "history": []}


async def _measure(spec: dict, items: list[dict], repeats: int, base_url: str, key: str, model: str, judge: str,
                   context: int, on_repeat=None) -> tuple[list[dict], list[str]]:
    """Her tekrar bir Langfuse deneyi (sıralı); yönlendirici logu koşu boyunca dinlenir, logger seviyesi sonda eski
    hâline döner. Motor ya da yargıç HTTP hatası satıra `error` olarak yazılır, koşu sürer.
    `on_repeat(rows, urls, tekrar)` her tekrardan sonra (ara rapor)."""
    route_log, logger = RouteLog(), logging.getLogger("hisar.agent")    # = AGENT_LOGGER (sabit ad, test_logging)
    level = logger.level
    logger.setLevel(logging.INFO)
    logger.addHandler(route_log)

    async def task(item: dict) -> dict:
        sc = item["scenario"]
        out, route, claims = {**EMPTY_OUT, "error": None}, None, []
        async with httpx.AsyncClient(base_url=base_url, timeout=600) as http:
            try:
                out = await engine_bench.run_retrieval(
                    http, key, model, context, patterns_eval.LIMITS,
                    spec["instructions"][item["instructions"]]["text"], item["mode"],
                    [(t["q"], t["hits"]) for t in sc["turns"]], on_turn=route_log.turn)
                route = route_log.last
                if judged(sc) and out["answer"].strip():
                    claims = await _judge(http, key, judge, source(sc, out), out["answer"])
            except httpx.HTTPError as exc:          # bir öğe düşerse deney sürer; satırda görünür
                out, claims = {**out, "error": f"{type(exc).__name__}"}, None
        return {**out, "route": route, "claims": claims}

    rows: list[dict] = []
    urls: list[str] = []
    try:
        for rep in range(1, repeats + 1):
            count = iter(range(1, len(items) + 1))

            def progress(res: experiments.Result, rep: int = rep, count=count) -> None:
                print(f"[{rep}/{repeats} {next(count):3}/{len(items)}] {res.item['id']} "
                      f"{'GEÇTİ' if res.scores['ok'] else 'KALDI'} ({res.output['seconds']:.0f} sn)", flush=True)

            done, url = await experiments.run("hisar-eval/patterns/retrieval", "Arama kipi (RM, sahte arama)",
                                              experiments.run_name(f"retrieval-{rep}"), items, task, [_evaluate],
                                              progress)
            urls += [url] if url else []
            rows += [row(res, rep) for res in done]
            if on_repeat:
                on_repeat(rows, urls, rep)
    finally:
        logger.removeHandler(route_log)
        logger.setLevel(level)
    return rows, urls


async def main() -> int:
    args = _parse()
    spec = load_set()
    modes = [RetrievalMode(m.strip()) for m in args.mode.split(",") if m.strip()]
    names = [x.strip() for x in args.instructions.split(",") if x.strip()] or list(spec["instructions"])
    unknown = set(names) - set(spec["instructions"])
    if unknown:
        print(f"bilinmeyen talimat: {', '.join(sorted(unknown))}", file=sys.stderr)
        return 2
    items = matrix(spec, modes, names, args.n)
    if args.dry_run:
        _dry_run(spec, items, args.r)
        return 0
    s = patterns_eval.EvalSettings()
    if not s.litellm_master_key:
        print("LITELLM_MASTER_KEY gerekli (infra/.env)", file=sys.stderr)
        return 2
    cat = catalog(s.models_file, s.model_backend)
    model, judge, context = cat.name("strong"), cat.name("judge"), cat.model("strong").context
    async with httpx.AsyncClient(base_url=s.litellm_base_url, timeout=600) as admin:
        r = await admin.post("/key/generate", headers={"Authorization": f"Bearer {s.litellm_master_key}"}, json={
            "key_alias": f"eval/retrieval-{uuid.uuid4().hex[:8]}", "duration": "12h",
            "models": sorted({model, judge}), "metadata": {"purpose": "eval"}})
        r.raise_for_status()
        key, token = r.json()["key"], r.json().get("token") or r.json()["key"]
        patterns_eval.REPORTS.mkdir(exist_ok=True)
        out_file = patterns_eval.REPORTS / f"{date.today().isoformat()}-patterns-retrieval.md"

        def write(rows: list[dict], urls: list[str], done: int) -> None:  # her tekrardan sonra: önceki kaybolmaz
            out_file.write_text(report(spec, rows, model, judge, done, urls, expected=len(items) * done),
                                encoding="utf-8")
        try:
            await _measure(spec, items, args.r, s.litellm_base_url, key, model, judge, context, on_repeat=write)
        finally:
            await admin.post("/key/delete", headers={"Authorization": f"Bearer {s.litellm_master_key}"},
                             json={"keys": [token]})
    print(out_file)
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
