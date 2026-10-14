"""Asistan şablonu değerlendirmesi (docs/07 › Değerlendirme), ürün katmanı (H19): senaryo seti → skor raporu.

Çalışan yığına müşterinin yolundan gider: genel API `POST /v1/chat/completions` (model `assistant:eval-<şablon>`),
`EVAL_API_KEY` ile. İç koda import yok. Kurumdaki derlem, asistan ve anahtar önce kurulur (operatör aracı):

    cd infra && make eval-setup s=<kurum> t=ik-politika          # anahtarı bir kez gösterir → infra/.env EVAL_API_KEY
    cd infra && make eval-assistant t=ik-politika [n=5]          # n: ilk n senaryo (hızlı deneme)
    cd infra && make eval-setup s=<kurum> t=ik-politika rm=1     # kurulumu sil

Harcama kurumun takımına yazılır (müşterinin gördüğü gibi).
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import sys
import time
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import httpx
import yaml

HERE = Path(__file__).resolve().parent
ENV_FILE = HERE.parents[1] / "infra" / ".env"
REPORTS = HERE.parent / "reports"
# Türkçe olumsuzluk çekimleri (2026-10-04 koşusunda "bulunmamaktadır", "bahsedilmemektedir" kaçırılmıştı)
REFUSAL = ("bulunamadı", "bulamadım", "bulunmamaktadır", "bulunmuyor", "yer almıyor", "yer almamaktadır",
           "düzenlenmemiş", "bilgi yok", "belirtilmemiş", "belirtilmemektedir", "bahsedilmemiş",
           "bahsedilmemektedir", "geçmiyor", "geçmemektedir", "içermiyor", "içermemektedir", "mevcut değil")


def env(name: str, default: str | None = None) -> str | None:
    """Ortam değişkeni, yoksa infra/.env (sır ekrana yazılmaz)."""
    if os.environ.get(name):
        return os.environ[name]
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            key, sep, value = line.partition("=")
            if sep and key.strip() == name:
                return value.split(" #", 1)[0].strip() or default
    return default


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
    notes: list[str] = field(default_factory=list)


def score(s: dict, answer: str, sources: list[dict], steps: list[dict], not_found: bool = False) -> Score:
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
    passed = facts_ok and cite_ok is not False and refused is not False
    return Score(passed, facts_ok, cite_ok, refused, used_calculate, notes)


async def ask(http: httpx.AsyncClient, model: str, question: str) -> dict:
    """Genel API; cevap, kaynaklar, adımlar ve "bulunamadı" işareti `metadata`'da (docs/03)."""
    r = await http.post("/v1/chat/completions", json={"model": model, "messages": [{"role": "user",
                                                                                      "content": question}]})
    if r.status_code != 200:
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


def _report(template: str, results: list[dict], spec: dict, elapsed: float) -> tuple[str, dict]:
    n = len(results)
    passed = sum(r["passed"] for r in results)
    by_kind: dict[str, list[dict]] = {}
    for r in results:
        by_kind.setdefault(r["kind"], []).append(r)
    cites = [r for r in results if r["cite_ok"] is not None]
    refuse = by_kind.get("refuse", [])
    calc = by_kind.get("calc", [])
    summary = {
        "template": template, "date": date.today().isoformat(), "scenarios": n, "passed": passed,
        "score": round(passed / n, 3) if n else 0,
        "citation": round(sum(r["cite_ok"] for r in cites) / len(cites), 3) if cites else None,
        "refusal": round(sum(r["passed"] for r in refuse) / len(refuse), 3) if refuse else None,
        "calculate_used": f"{sum(r['used_calculate'] for r in calc)}/{len(calc)}",
        "avg_seconds": round(sum(r["seconds"] for r in results) / n, 1) if n else 0,
    }
    full = n == len(spec["scenarios"])
    summary["verified"] = bool(full and summary["score"] >= spec["pass_threshold"]
                               and (summary["refusal"] or 0) >= spec["refuse_threshold"])
    lines = [
        f"# Değerlendirme: {template} — {summary['date']}", "",
        f"Yol: genel API (`/v1/chat/completions`, çalışan yığın; asistan `eval-{template}`, derlem "
        f"`evals/search/corpus`). Süre: {elapsed / 60:.1f} dk.", "",
        "| Ölçüt | Değer | Eşik |", "|---|---|---|",
        f"| Genel başarı | **{passed}/{n} ({summary['score']:.0%})** | ≥ {spec['pass_threshold']:.0%} |",
        f"| Doğru maddeye atıf | {summary['citation']:.0%} |  |" if summary["citation"] is not None else "",
        f"| Kapsam dışında uydurmama | {summary['refusal']:.0%} | ≥ {spec['refuse_threshold']:.0%} |"
        if summary["refusal"] is not None else "",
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


def rescore(template: str, spec: dict, path: Path) -> int:
    """Puanlayıcı düzeltildiğinde: kayıtlı cevaplar yeniden puanlanır. Kaynak/adım bilgisi olmayan eski
    kayıtlarda atıf ve hesap sütunları eski değerini korur (yalnızca metin ölçütleri yeniden hesaplanır)."""
    old = json.loads(path.read_text(encoding="utf-8"))
    by_id = {s["id"]: s for s in spec["scenarios"]}
    results = []
    for r in old["results"]:
        sc = score(by_id[r["id"]], r["answer"], r.get("sources", []), r.get("steps", []))
        cite_ok = sc.cite_ok if "sources" in r else r["cite_ok"]
        passed = sc.facts_ok and cite_ok is not False and sc.refused is not False
        results.append({**r, "passed": passed, "cite_ok": cite_ok, "notes": sc.notes,
                        "used_calculate": sc.used_calculate if "steps" in r else r["used_calculate"]})
    elapsed = sum(r["seconds"] for r in results)
    report, summary = _report(template, results, spec, elapsed)
    summary["date"] = old["summary"]["date"]
    report = report.replace("# Değerlendirme:", "# Değerlendirme (yeniden puanlandı):", 1)
    path.with_suffix(".md").write_text(report, encoding="utf-8")
    path.write_text(json.dumps({"summary": summary, "results": results, "rescored_from": old["summary"]},
                               ensure_ascii=False, indent=1), encoding="utf-8")
    print(report)
    return 0


async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("template")
    ap.add_argument("-n", type=int, default=0, help="yalnızca ilk n senaryo")
    ap.add_argument("--rescore", type=Path, help="kayıtlı sonuç JSON'unu modeli çağırmadan yeniden puanla")
    args = ap.parse_args()
    spec = yaml.safe_load((HERE / f"{args.template}.yaml").read_text(encoding="utf-8"))
    if args.rescore:
        return rescore(args.template, spec, args.rescore)
    key = env("EVAL_API_KEY")
    if not key:
        print("EVAL_API_KEY gerekli (make eval-setup; infra/.env)", file=sys.stderr)
        return 2
    base = env("EVAL_API_URL") or f"http://{env('API_HOST', 'api.localhost')}:{env('PROXY_PORT', '8088')}"
    scenarios = spec["scenarios"][: args.n or None]
    model = f"assistant:eval-{args.template}"
    started, results = time.perf_counter(), []
    async with httpx.AsyncClient(base_url=base, timeout=300, headers={"Authorization": f"Bearer {key}"}) as http:
        for i, s in enumerate(scenarios, 1):
            t0 = time.perf_counter()
            try:
                reply = await ask(http, model, s["q"])
            except (httpx.HTTPError, RuntimeError) as exc:      # bir senaryo düşerse set sürer
                reply = {"answer": f"HATA: {exc}", "sources": [], "steps": [], "not_found": False}
            sc = score(s, reply["answer"], reply["sources"], reply["steps"], reply["not_found"])
            secs = time.perf_counter() - t0
            results.append({"id": s["id"], "kind": s["kind"], "q": s["q"], "answer": reply["answer"],
                            "sources": reply["sources"], "steps": reply["steps"],
                            "passed": sc.passed, "cite_ok": sc.cite_ok, "used_calculate": sc.used_calculate,
                            "notes": sc.notes, "seconds": round(secs, 1)})
            print(f"[{i:2}/{len(scenarios)}] {s['id']} {'GEÇTİ' if sc.passed else 'KALDI'} "
                  f"({secs:.0f} sn) {'; '.join(sc.notes)}", flush=True)
    report, summary = _report(args.template, results, spec, time.perf_counter() - started)
    REPORTS.mkdir(exist_ok=True)
    partial = "" if len(scenarios) == len(spec["scenarios"]) else f"-ilk{len(scenarios)}"
    stem = f"{summary['date']}-{args.template}{partial}"
    (REPORTS / f"{stem}.md").write_text(report, encoding="utf-8")
    (REPORTS / f"{stem}.json").write_text(json.dumps({"summary": summary, "results": results}, ensure_ascii=False,
                                                     indent=1), encoding="utf-8")
    print("\n" + report)
    print(f"Rapor: evals/reports/{stem}.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
