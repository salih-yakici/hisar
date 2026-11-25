"""Asistan şablonu değerlendirmesi (docs/07 › Değerlendirme), ürün katmanı (H19): senaryo seti → skor raporu.

Çalışan yığına müşterinin yolundan gider: genel API `POST /v1/chat/completions` (model `assistant:eval-<şablon>`),
`EVAL_API_KEY` ile. İç koda import yok. Kurumdaki derlem, asistan ve anahtar önce kurulur (operatör aracı):

    cd infra && make eval-setup s=<kurum> t=hr-policy          # anahtarı bir kez gösterir → infra/.env EVAL_API_KEY
    cd infra && make eval-assistant t=hr-policy [n=5]          # n: ilk n senaryo (hızlı deneme)
    # kip etiketi (RM K7); make dışında içe aktarma yolu PYTHONPATH'le (infra/Makefile EVAL_PY):
    cd ../backend && PYTHONPATH=.:../evals uv run python ../evals/assistants/run_eval.py hr-policy --mode routed
    cd infra && make eval-setup s=<kurum> t=hr-policy rm=1     # kurulumu sil

Harcama kurumun takımına yazılır (müşterinin gördüğü gibi).
"""
from __future__ import annotations

import argparse
import asyncio
import re
import sys
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from http import HTTPStatus
from pathlib import Path

import experiments
import httpx
import yaml
from experiments import env

HERE = Path(__file__).resolve().parent
REPORTS = HERE.parent / "reports"
# Türkçe olumsuzluk çekimleri (2026-10-04 koşusunda "bulunmamaktadır", "bahsedilmemektedir" kaçırılmıştı)
REFUSAL = ("bulunamadı", "bulamadım", "bulunmamaktadır", "bulunmuyor", "yer almıyor", "yer almamaktadır",
           "düzenlenmemiş", "bilgi yok", "belirtilmemiş", "belirtilmemektedir", "bahsedilmemiş",
           "bahsedilmemektedir", "geçmiyor", "geçmemektedir", "içermiyor", "içermemektedir", "mevcut değil")
DOCUMENT_READS = ("search_documents", "get_document")      # "arama koştu" (RM K6)
SEARCH_KINDS = ("fact", "calc", "refuse")                  # aramadan cevap kusur
MODES = ("auto", "routed", "always")                       # asistanın arama kipi (portalda seçilir, RM K7)
DEFAULT_MODE = "always"            # etiket yoksa (TL 2026-11-24: "Etiket yoksa always say"; varsayılan kip, K4)
NO_LABEL_WARNING = "kip etiketi yok; always sayıldı — routed ölçerken --mode verin"



# --- puanlama (saf) ---

def norm(text: str) -> str:
    text = text.replace("İ", "i").replace("I", "ı").lower()
    text = re.sub(r"(?<=\d)[.](?=\d{3}\b)", "", text)          # 360.000 → 360000 (1,5 korunur)
    return re.sub(r"\s+", " ", text)


@dataclass
class Score:
    passed: bool
    facts_ok: bool
    cite_ok: bool | None
    refused: bool | None
    used_calculate: bool
    searched: bool = False
    chat_ok: bool | None = None
    notes: list[str] = field(default_factory=list)


def score(s: dict, answer: str, sources: list[dict], steps: list[dict], *, not_found: bool = False) -> Score:
    a, notes = norm(answer), []
    facts_ok = all(any(norm(alt) in a for alt in group) for group in s.get("expect", []))
    if not facts_ok:
        notes.append("beklenen bilgi yok")
    cited = {int(n) for n in re.findall(r"\[(\d{1,3})\]", answer)}
    cite_ok = None
    if "cite" in s:
        cite_ok = any(src["n"] in cited and norm(s["cite"]) in norm(" › ".join(src["heading_path"]))
                      for src in sources)
        if not cite_ok:
            notes.append("doğru maddeye atıf yok")
    refused = None
    if s["kind"] == "refuse":
        refused = not_found or any(p in a for p in REFUSAL)
        invented = [x for x in s.get("expect_not", []) if norm(x) in a]
        if invented:
            refused = False
            notes.append(f"uydurma: {', '.join(invented)}")
        elif not refused:
            notes.append("kapsam dışı soruya cevap uydurdu")
    used_calculate = any(st["tool"] == "calculate" and st["ok"] for st in steps)
    searched = any(st["tool"] in DOCUMENT_READS for st in steps)
    if s["kind"] in SEARCH_KINDS and not searched:
        notes.append("aramadan cevap")
    chat_ok = None
    if s["kind"] == "chat":
        chat_ok = not searched and not sources and not not_found and bool(a.strip())
        notes += [n for n, bad in (("sohbette arandı", searched), ("sohbette kaynak", bool(sources)),
                                   ("sabit bulunamadı", not_found), ("boş cevap", not a.strip())) if bad]
    passed = facts_ok and cite_ok is not False and refused is not False and chat_ok is not False \
        and (searched or s["kind"] not in SEARCH_KINDS)
    return Score(passed, facts_ok, cite_ok, refused, used_calculate, searched, chat_ok, notes)


async def ask(http: httpx.AsyncClient, model: str, question: str) -> dict:
    """Genel API; cevap, kaynaklar, adımlar ve "bulunamadı" işareti `metadata`'da (docs/03)."""
    r = await http.post("/v1/chat/completions", json={"model": model, "messages": [{"role": "user",
                                                                                      "content": question}]})
    if r.status_code != HTTPStatus.OK:
        code = (r.json().get("error") or {}).get("code") if r.headers.get("content-type", "").startswith(
            "application/json") else None
        raise RuntimeError(f"HTTP {r.status_code} {code or ''}".strip())
    body = r.json()
    meta = body.get("metadata") or {}
    return {"answer": body["choices"][0]["message"]["content"] or "",
            "sources": [{"n": x["n"], "heading_path": list(x.get("heading_path") or ())}
                        for x in meta.get("sources") or ()],
            "steps": [{"tool": x["tool"], "ok": bool(x.get("ok"))} for x in meta.get("steps") or ()],
            "not_found": "not_found" in meta}


def _report(template: str, results: list[dict], spec: dict, elapsed: float, mode: str | None = None,
            ) -> tuple[str, dict]:
    labelled = mode is not None
    mode = mode or DEFAULT_MODE
    knowledge = [r for r in results if r["kind"] != "chat"]     # genel başarı sohbetsiz: always'te sohbet arar
    n = len(knowledge)
    passed = sum(r["passed"] for r in knowledge)
    by_kind: dict[str, list[dict]] = {}
    for r in results:
        by_kind.setdefault(r["kind"], []).append(r)
    cites = [r for r in results if r["cite_ok"] is not None]
    refuse = by_kind.get("refuse", [])
    calc = by_kind.get("calc", [])
    chat = by_kind.get("chat", [])
    grounded = [r for r in results if r["kind"] in SEARCH_KINDS]
    summary = {
        "template": template, "date": datetime.now(UTC).date().isoformat(), "scenarios": n, "passed": passed,
        "score": round(passed / n, 3) if n else 0,
        "citation": round(sum(r["cite_ok"] for r in cites) / len(cites), 3) if cites else None,
        # Uydurmama: `refused`'dan (arama şartı ayrı satırda, "Aramadan cevap"; iki kez cezalandırılmaz)
        "refusal": round(sum(bool(r["refused"]) for r in refuse) / len(refuse), 3) if refuse else None,
        "chat": round(sum(r["passed"] for r in chat) / len(chat), 3) if chat else None,
        "unsearched": f"{sum(not r['searched'] for r in grounded)}/{len(grounded)}",
        "mode": mode, "mode_labelled": labelled,
        "calculate_used": f"{sum(r['used_calculate'] for r in calc)}/{len(calc)}",
        "avg_seconds": round(sum(r["seconds"] for r in results) / len(results), 1) if results else 0,
    }
    full = len(results) == len(spec["scenarios"])
    # Sohbet kapısı yalnızca ön kararı olan kipte (auto, routed): always her ilk turda arar; etiket yoksa always
    chat_gate = mode != "always" and summary["chat"] is not None
    summary["verified"] = bool(full and summary["score"] >= spec["pass_threshold"]
                               and (summary["refusal"] or 0) >= spec["refuse_threshold"]
                               and (not chat_gate or summary["chat"] >= spec["chat_threshold"]))
    chat_limit = f"≥ {spec['chat_threshold']:.0%}" if chat_gate else "(bilgi: always her ilk turda arar)"
    lines = [
        f"# Değerlendirme: {template} — {summary['date']}", "",
        f"Yol: genel API (`/v1/chat/completions`, çalışan yığın; asistan `eval-{template}`, derlem "
        f"`evals/search/corpus`). Arama kipi: {mode} (asistanın portaldaki ayarı). "
        f"Süre: {elapsed / 60:.1f} dk.", "",
        *([] if labelled else [f"**Uyarı: {NO_LABEL_WARNING}.**", ""]),
        "| Ölçüt | Değer | Eşik |", "|---|---|---|",
        f"| Genel başarı (sohbet hariç) | **{passed}/{n} ({summary['score']:.0%})** | "
        f"≥ {spec['pass_threshold']:.0%} |",
        f"| Doğru maddeye atıf | {summary['citation']:.0%} |  |" if summary["citation"] is not None else "",
        f"| Kapsam dışında uydurmama | {summary['refusal']:.0%} | ≥ {spec['refuse_threshold']:.0%} |"
        if summary["refusal"] is not None else "",
        f"| Sohbette arama ve sabit bulunamadı yok | {summary['chat']:.0%} | {chat_limit} |"
        if summary["chat"] is not None else "",
        f"| Aramadan cevap (fact, calc, refuse) | {summary['unsearched']} | 0 (kusur) |",
        f"| Hesap sorularında calculate kullanımı | {summary['calculate_used']} | (bilgi) |",
        f"| Ortalama cevap süresi | {summary['avg_seconds']} sn | (bilgi) |", "",
        f"**Sonuç: {'doğrulanmış rozeti verilebilir' if summary['verified'] else 'doğrulanmış DEĞİL'}**"
        + ("" if full else " (kısmi koşu — rozet yalnızca tam setle)"), "",
        "## Tür kırılımı", "", "| Tür | Geçen |", "|---|---|",
        *[f"| {k} | {sum(r['passed'] for r in v)}/{len(v)} |" for k, v in by_kind.items()], "",
        "## Kalanlar", "",
    ]
    failed = [r for r in results if not r["passed"]]
    lines += [f"- **{r['id']}** {r['q']} — {'; '.join(r['notes'])}\n  > {r['answer'][:300].replace(chr(10), ' ')}"
              for r in failed] or ["Yok."]
    return "\n".join(line for line in lines if line is not None) + "\n", summary



def _items(spec: dict, n: int) -> list[dict]:
    return [{"id": sc["id"], "input": {"q": sc["q"]},
             "expected_output": {k: sc[k] for k in ("expect", "cite", "expect_not") if k in sc},
             "metadata": {"kind": sc["kind"]}, "scenario": sc} for sc in spec["scenarios"][: n or None]]


async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("template")
    ap.add_argument("-n", type=int, default=0, help="yalnızca ilk n senaryo")
    ap.add_argument("--mode", choices=MODES, help="asistanın arama kipi (etiket; kip portalda seçilir; yoksa always)")
    args = ap.parse_args()
    spec = yaml.safe_load((HERE / f"{args.template}.yaml").read_text(encoding="utf-8"))
    key = env("EVAL_API_KEY")
    if not key:
        print("EVAL_API_KEY gerekli (make eval-setup; infra/.env)", file=sys.stderr)
        return 2
    base = env("EVAL_API_URL") or f"http://{env('API_HOST', 'api.localhost')}:{env('PROXY_PORT', '8088')}"
    model, items = f"assistant:eval-{args.template}", _items(spec, args.n)
    count = iter(range(1, len(items) + 1))

    async def task(item: dict) -> dict:
        t0 = time.perf_counter()
        async with httpx.AsyncClient(base_url=base, timeout=300, headers={"Authorization": f"Bearer {key}"}) as http:
            try:
                reply = await ask(http, model, item["input"]["q"])
            except (httpx.HTTPError, RuntimeError) as exc:      # bir senaryo düşerse set sürer
                reply = {"answer": f"HATA: {exc}", "sources": [], "steps": [], "not_found": False}
        return {**reply, "seconds": round(time.perf_counter() - t0, 1)}

    def evaluate(item: dict, out: dict) -> list[dict]:
        sc = score(item["scenario"], out["answer"], out["sources"], out["steps"], not_found=out["not_found"])
        return [{"name": "passed", "value": 1 if sc.passed else 0, "comment": "; ".join(sc.notes) or None},
                {"name": "searched", "value": 1 if sc.searched else 0},
                *([{"name": "cite_ok", "value": 1 if sc.cite_ok else 0}] if sc.cite_ok is not None else [])]

    def progress(r: experiments.Result) -> None:
        print(f"[{next(count):2}/{len(items)}] {r.item['id']} {'GEÇTİ' if r.scores['passed'] else 'KALDI'} "
              f"({r.output['seconds']:.0f} sn)", flush=True)

    started = time.perf_counter()
    done, url = await experiments.run(f"hisar-eval/assistant/{args.template}", f"Asistan şablonu: {args.template}",
                                 experiments.run_name("-".join(filter(None, (args.template, args.mode)))), items,
                                 task, [evaluate], progress)
    results = []
    for r in done:
        s, out = r.item["scenario"], r.output
        sc = score(s, out["answer"], out["sources"], out["steps"], not_found=out["not_found"])
        results.append({"id": s["id"], "kind": s["kind"], "q": s["q"], "answer": out["answer"], "passed": sc.passed,
                        "cite_ok": sc.cite_ok, "used_calculate": sc.used_calculate, "searched": sc.searched,
                        "refused": sc.refused,
                        "notes": sc.notes, "seconds": out["seconds"]})
    report, summary = _report(args.template, results, spec, time.perf_counter() - started, args.mode)
    REPORTS.mkdir(exist_ok=True)
    partial = "" if len(items) == len(spec["scenarios"]) else f"-ilk{len(items)}"
    stem = f"{summary['date']}-{args.template}{partial}" + (f"-{args.mode}" if args.mode else "")
    (REPORTS / f"{stem}.md").write_text(report, encoding="utf-8")
    print("\n" + report)
    print(f"Rapor: evals/reports/{stem}.md" + (f"\nLangfuse: {url}" if url else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
