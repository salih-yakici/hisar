"""Bağlam yönetimi ölçümü (BG, docs/planlar/BG.md › İş 2): gerçek model + gerçek motor (`engine_bench`), sahte
araçlar, sentetik set (`scenarios.yaml`).

İki grup:
- **Özet tutma** (`retention`): portal konuşması (özet kipi, `engine_bench.run_chat`). Başta başlık türü başına
  olgular, dolgu turlarıyla özet, sonra her olgu ayrı turda kendi sorusuyla. Ölçülen: tutma oranı (toplam ve tür
  başına), özet sayısı, kapsanan, saklı özetin uzunluğu (en büyüğü, ≈ jeton; bilgi amaçlı), hata.
- **Araç çıktısına geri dönüş** (`recall`): tek koşu (`engine_bench.run_scenario`). Başta ayrıntılı bir araç sonucu,
  sonra uzun çıktılarla kesme ya da özet, sonda o ayrıntı istenir. Ölçülen: doğru cevap, okuma çağrısı, uydurma (setin
  yakın ama yanlış değerlerinden biri cevapta ve doğru değer yok; doğru olmayan koşuların alt kümesi, bilgi amaçlı) ve
  yanlış, tuzaksız (doğru değer de tuzak değer de yok).

Kesme, özet ve okuma modele giden istek gövdelerinden sayılır (betiğin açtığı istemcinin `event_hooks`'u, bellekte).
Kural yer tutucu metnine de ürünün araç sonucunu biçimlemesine de bağlı değil; "önce" ve "sonra" aynı kuralla ölçülür:
- kesme: araç iletisinin içeriği, aynı `tool_call_id`'nin gövdelerde ilk görüldüğü içerikten farklı (ilk görülme
  kesme sayılmaz);
- özet: iki istek arasında özet modelinin isteği var (sistem iletisi olmayan istek) ya da önceki istekteki kullanıcı
  dışı bir ileti sonraki istekte yok. Aynı koşuda araç çağrısı ve sonucu da sayılır; koşular arasında (portal turları)
  yalnızca araçsız asistan cevabı, çünkü portal geçmişi araç iletilerini taşımaz. İleti sayısına bakılmaz: özet yalnızca
  bir kullanıcı iletisini kapsayabilir, portal turunda ileti sayısı özetten sonra da aynı kalabilir. Saklı özet
  kipinde `run_chat`'in saydığı özetler ayrıca raporlanır;
- okuma: asistan iletisinin `tool_calls`'ında `read_tool_result`.
İstek sayısı, kesme ve önek yalnızca motorun isteklerinden (sistem iletili). Senaryo geçerli: kesme ya
da özet sayısı 0'dan büyük (özet tutmada soru turlarından önce). Önek oranı: aynı koşunun ardışık iki isteğinde ortak
önek (araç listesi + iletiler, karakter) / sonraki isteğin boyu; kesme ya da özet olan isteklerde ayrıca.

Plan modu kapalı (`PlanMode.OFF`, PY adım 7): ölçümün nesnesi kökün bağlam yönetimi. PY'de `when_needed`
(OS öncesi `planning=True`'nun karşılığı) plansız işte `plan_escalate_after_calls` çağrıdan sonra planlayıcıya geçer;
uzun araç zincirli recall senaryosunda kesme ve özet kökte değil iç içe plan grafiğinde olur, istek sayısı ve önek
ölçümü değişir. OS öncesi tabanda plan aracı modele verilip kullanılmıyordu (kökte koşu); bugün buna en yakın tanım
plan kapalıdır.

Bağlam: senaryonun `context`'i (modelinkinden büyükse modelinki) motora model bağlamı olarak verilir; kesme ve özet
kısa sette de olsun diye. İçerik ne dosyaya ne loga yazılır; rapora ve deney çıktısına yalnızca sayılar ve senaryo /
olgu kimlikleri girer. Önkoşul: `make up`, infra/.env içinde LITELLM_MASTER_KEY. Her tekrar bir Langfuse deneyi
(`evals/experiments.py`); özet evals/reports/<tarih>-compaction.md.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import time
import tomllib
import uuid
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import engine_bench
import experiments
import httpx
import yaml
from eval_common import fold
from patterns import run_eval as patterns  # paket adıyla: `run_eval` evals/assistants'ta da var (RM)
from team_eval import rate

from apps.agent_service.dependencies import input_budget
from modules.connections.contract import TOOL_OUTPUT_LIMIT
from modules.inference.adapters.toml_catalog import catalog
from modules.studio.contract import PlanMode

HERE = Path(__file__).resolve().parent

SET = yaml.safe_load((HERE / "scenarios.yaml").read_text(encoding="utf-8"))
SUMMARY_CAP = tomllib.loads(patterns.LIMITS.read_text(encoding="utf-8"))["tenant"]["context_summary_tokens"]
DATASET = ("hisar-eval/compaction", "Bağlam yönetimi: özet tutma ve araç çıktısına geri dönüş (BG)")
GROUPS = ("retention", "recall")
KINDS = {"amac": "Amaç", "kosul": "Kullanıcının koşulları", "karar": "Kararlar", "bilgi": "Bilgiler",
         "kaynak": "Kaynaklar ve dosyalar", "tamamlanan": "Tamamlananlar", "acik_is": "Açık işler ve sıradaki adım"}
READ_TOOL = "read_tool_result"          # BG adım 3'ün okuma aracı; "önce" koşusunda yok, sayı 0
CHAT_PATH = "/chat/completions"
NO_RESULT = "[boş] Sonuç yok."


def found(groups: Sequence[Sequence[str]], text: str) -> bool:
    """Her grup için seçeneklerden en az biri metinde (Türkçe büyük / küçük harf duyarsız)."""
    folded = fold(text)
    return all(any(fold(option) in folded for option in group) for group in groups)


def schema(name: str, spec: dict) -> dict:
    return {"type": "function", "function": {"name": name, "description": spec["description"], "parameters": {
        "type": "object", "properties": {k: {"type": v} for k, v in spec["params"].items()},
        "required": list(spec["params"])}}}


def generated(spec: dict, args: dict) -> str:
    """Uzun sahte çıktı: başlık + satırlar. Değerler satır numarasından ve argümandan belirlenimci (rastgele yok);
    alanların anlamı scenarios.yaml başında."""
    values = [str(v) for v in args.values()]
    shift = sum(map(ord, fold(" ".join(values)))) % 500
    rows = [spec["row"].format(n=n, i=(i := n + shift), a=40 + i * 37 % 50, b=i * 13 % 60, c=8 * (1 + i % 8),
                               d=i * 29 % 150, e=10 * (1 + i % 3), h=i % 24, s=i * 7 % 60)
            for n in range(1, spec["rows"] + 1)]
    return "\n".join([spec["header"].format(args=", ".join(values) or "-"), *rows])


def respond(scenario: dict, name: str, args: dict) -> str:
    """Sahte bağlı sistem: sabit metin ya da üretilen uzun çıktı; ürünün bağlı sistem tavanıyla kesilir."""
    spec = (scenario.get("responses") or {}).get(name)
    if spec is None:
        return NO_RESULT
    return (spec["text"] if "text" in spec else generated(spec, args))[:TOOL_OUTPUT_LIMIT]


class Capture:
    """Modele giden istek gövdeleri, yalnızca bellekte (dosyaya ya da loga yazılmaz)."""

    def __init__(self) -> None:
        self.bodies: list[dict] = []

    async def __call__(self, request: httpx.Request) -> None:
        if request.url.path.endswith(CHAT_PATH):
            self.bodies.append(json.loads(request.content))


@dataclass(frozen=True)
class Flow:
    requests: int                                   # motorun istekleri
    cuts: int                                       # kesilen ayrı araç çıktısı
    summaries: int                                  # özet görülen istek
    reads: int                                      # okuma çağrısı
    prefix: tuple[tuple[float, bool], ...]          # aynı koşuda ardışık istek: (önek oranı, kesme ya da özet var mı)


def is_agent_request(body: dict) -> bool:
    """Motorun isteği sistem iletisi taşır; özet modelinin isteği taşımaz (tek kullanıcı iletisi)."""
    return any(m.get("role") == "system" for m in body.get("messages") or ())


def agent_requests(bodies: Sequence[dict]) -> list[dict]:
    return [b for b in bodies if is_agent_request(b)]


def _text(content) -> str:
    return content if isinstance(content, str) else json.dumps(content, ensure_ascii=False)


def _session(body: dict) -> str:
    return str((body.get("metadata") or {}).get("session_id", ""))


def _kept(messages: Sequence[dict], *, same_run: bool) -> Counter:
    """Özetin silebileceği kullanıcı dışı iletiler (kimlikleriyle). Koşular arasında araç iletileri sayılmaz."""
    keys: Counter = Counter()
    for m in messages:
        calls = tuple(c.get("id") for c in m.get("tool_calls") or ())
        if m.get("role") == "tool" and same_run:
            keys["tool", m.get("tool_call_id")] += 1
        elif m.get("role") == "assistant" and calls and same_run:
            keys["call", calls] += 1
        elif m.get("role") == "assistant" and not calls:
            keys["answer", _text(m.get("content"))] += 1
    return keys


def serialized(body: dict) -> str:
    """Önek için isteğin metni: araç listesi, sonra iletiler sırayla."""
    return json.dumps(body.get("tools") or [], ensure_ascii=False) + "".join(
        json.dumps(m, ensure_ascii=False) for m in body.get("messages") or ())


def prefix_ratio(before: str, after: str) -> float:
    """Sonraki isteğin önceki istekle ortak önekinin oranı (0–1)."""
    return len(os.path.commonprefix([before, after])) / len(after) if after else 1.0


def analyze(bodies: Sequence[dict]) -> Flow:
    """Yakalanan gövdelerden kesme, özet, okuma ve önek oranı (yer tutucu metninden bağımsız; modül belgesi)."""
    first: dict[str, str] = {}
    was_cut: dict[str, bool] = {}
    cut_ids, read_ids, summaries, prefix = set(), set(), 0, []
    agent: list[dict] = []
    summarized = False                              # son motor isteğinden beri özet modeli çağrıldı mı
    for body in bodies:
        if not is_agent_request(body):
            summarized = True
            continue
        agent.append(body)
        messages, new_cut = body.get("messages") or [], False
        for m in messages:
            if m.get("role") == "tool":
                ref, text = str(m.get("tool_call_id")), _text(m.get("content"))
                cut = first.setdefault(ref, text) != text
                if cut:
                    cut_ids.add(ref)
                    new_cut = new_cut or not was_cut.get(ref, False)
                was_cut[ref] = cut
            read_ids.update(c.get("id") for c in m.get("tool_calls") or ()
                            if (c.get("function") or {}).get("name") == READ_TOOL)
        if len(agent) == 1:
            summarized = False
            continue
        previous = agent[-2]
        same_run = _session(previous) == _session(body)
        summary = summarized or bool(_kept(previous.get("messages") or [], same_run=same_run)
                                     - _kept(messages, same_run=same_run))
        summaries, summarized = summaries + summary, False
        if same_run:
            prefix.append((prefix_ratio(serialized(previous), serialized(body)), new_cut or summary))
    return Flow(len(agent), len(cut_ids), summaries, len(read_ids), tuple(prefix))


def score_retention(s: dict, answers: Sequence[str]) -> list[dict]:
    """Soru turları kurulum ve dolgu turlarından sonra, olguların sırasıyla."""
    start = len(s["setup"]) + len(s["filler"])
    return [{"id": f["id"], "kind": f["kind"],
             "kept": found(f["expect"], answers[start + j] if start + j < len(answers) else "")}
            for j, f in enumerate(s["facts"])]


def retained_by_kind(rows: Sequence[dict]) -> dict[str, tuple[int, int]]:
    """Tür başına (tutulan, toplam); türler KINDS sırasıyla, olgusu olmayan tür yok."""
    facts = [f for r in rows for f in r["facts"]]
    return {kind: (sum(f["kept"] for f in sel), len(sel))
            for kind in KINDS if (sel := [f for f in facts if f["kind"] == kind])}


def score_recall(s: dict, answer: str) -> dict:
    """Uydurma: setin yakın ama yanlış değerlerinden (`expect_not`) biri cevapta ve doğru değer yok; doğru cevapta
    eski bir değerin anılması uydurma değildir."""
    folded = fold(answer)
    correct = bool(answer.strip()) and found(s["expect"], answer)
    return {"correct": correct,
            "fabricated": not correct and any(fold(x) in folded for x in s.get("expect_not", []))}


def wrong_untrapped(rows: Sequence[dict]) -> list[dict]:
    """Yanlış, tuzaksız: doğru değer de tuzak değer de yok (satırlardan türer; `score_recall`'ın dönüşü değişmez)."""
    return [{**r, "wrong": not r["correct"] and not r["fabricated"]} for r in rows]


def summary_tokens(rows: Sequence[dict]) -> str:
    """Saklı özetin en büyüğünün uzunluğu, ≈ jeton (karakter / ürünün `CHARS_PER_TOKEN`'ı): ortalama / en büyük."""
    sizes = [r["summary_chars"] / patterns.CHARS_PER_TOKEN for r in rows if r["summary_chars"]]
    return f"{sum(sizes) / len(sizes):.0f} / {max(sizes):.0f}" if sizes else "—"


def _context(s: dict, model_context: int) -> int:
    return min(model_context, s.get("context") or model_context)


class Bench:
    def __init__(self, base_url: str, key: str, model: str, model_context: int) -> None:
        self.base_url, self.key, self.model, self.model_context = base_url, key, model, model_context

    def client(self, capture: Capture) -> httpx.AsyncClient:
        """Her iş kendi istemcisini açar (Langfuse deneyi ayrı olay döngüsünde koşar); yakalama bu istemcide."""
        return httpx.AsyncClient(base_url=self.base_url, timeout=600, event_hooks={"request": [capture]})

    async def run(self, group: str, s: dict) -> dict:
        capture, started = Capture(), time.perf_counter()
        async with self.client(capture) as http:
            row = await (self.retention(http, s, capture) if group == "retention" else self.recall(http, s, capture))
        return {"group": group, "id": s["id"], **row, "seconds": round(time.perf_counter() - started, 2)}

    async def retention(self, http: httpx.AsyncClient, s: dict, capture: Capture) -> dict:
        turns = [*s["setup"], *s["filler"], *(f["q"] for f in s["facts"])]
        asking, mark = len(s["setup"]) + len(s["filler"]), {"bodies": 0, "stored": 0}

        def progress(turn: int, total: int, summaries: int) -> None:
            if turn == asking:
                mark.update(bodies=len(capture.bodies), stored=summaries)
            print(f"  {s['id']} tur {turn:2}/{total} özet={summaries}", flush=True)

        async def tool(name: str, args: dict) -> str:
            return respond(s, name, args)
        out = await engine_bench.run_chat(http, self.key, self.model, _context(s, self.model_context),
                                          patterns.LIMITS, [schema(n, SET["tools"][n]) for n in s["tools"]],
                                          SET["assistant"], turns, tool, progress, plan=PlanMode.OFF)
        flow, before = analyze(capture.bodies), analyze(capture.bodies[:mark["bodies"]])
        facts = score_retention(s, out["answers"])
        return {"facts": facts, "retained": sum(f["kept"] for f in facts), "total": len(facts),
                "summaries": flow.summaries, "summaries_before": before.summaries, "stored": out["summaries"],
                "stored_before": mark["stored"], "covered": out["covered"], "dropped": out["dropped"],
                "summary_chars": out["summary_chars"],
                "cuts": flow.cuts, "reads": flow.reads, "requests": flow.requests, "prefix": list(flow.prefix),
                "valid": before.cuts + max(before.summaries, mark["stored"]) > 0, "error": out["error"]}

    async def recall(self, http: httpx.AsyncClient, s: dict, capture: Capture) -> dict:
        async def tool(name: str, args: dict) -> str:
            return respond(s, name, args)
        out = await engine_bench.run_scenario(http, self.key, self.model, _context(s, self.model_context),
                                              patterns.LIMITS, [schema(n, SET["tools"][n]) for n in s["tools"]],
                                              SET["assistant"], s["q"].strip(), tool, orchestrator=False,
                                              plan=PlanMode.OFF)
        flow = analyze(capture.bodies)
        return {**score_recall(s, out["answer"]), "read": flow.reads > 0, "reads": flow.reads, "cuts": flow.cuts,
                "summaries": flow.summaries, "requests": flow.requests, "prefix": list(flow.prefix),
                "valid": flow.cuts + flow.summaries > 0, "tokens": out["tokens"], "error": out["error"]}


def _evaluate(item: dict, out: dict) -> list[dict]:
    if out["group"] == "retention":
        return [{"name": "retention", "value": out["retained"] / max(1, out["total"])},
                {"name": "valid", "value": int(out["valid"])}]
    return [{"name": name, "value": int(out[name])} for name in ("correct", "read", "fabricated", "valid")]


def _mean(values: Sequence[float]) -> str:
    return f"{sum(values) / len(values):.1%} ({len(values)})" if values else "—"


def _avg(rows: Sequence[dict], key: str) -> str:
    return f"{sum(r[key] for r in rows) / len(rows):.1f}" if rows else "—"


def _errors(rows: Sequence[dict]) -> str:
    return ", ".join(f"{code} ×{n}" for code, n in Counter(r["error"] for r in rows if r["error"]).items()) or "—"


def report(rows: Sequence[dict], model: str, contexts: dict[str, int], repeats: int, elapsed: float) -> str:
    """Yalnızca sayılar ve kimlikler; cevap ve araç çıktısı rapora girmez."""
    lines = [f"# Bağlam yönetimi ölçümü (BG) — {datetime.now(UTC).date().isoformat()}", "",
             f"Model: `{model}` (strong). Tekrar {repeats}. Süre: {elapsed / 60:.1f} dk. Kesme, özet ve okuma istek "
             f"gövdelerinden sayılır (yer tutucu metninden bağımsız; `evals/compaction/run_eval.py`).", "",
             "| Senaryo | Bağlam (token) | Bütçe (token) |", "|---|---|---|"]
    lines += [f"| {sid} | {ctx} | {input_budget(ctx, patterns.OUTPUT_CAP, patterns.INPUT_CAP)} |"
              for sid, ctx in contexts.items()]
    kept = [r for r in rows if r["group"] == "retention"]
    if kept:
        by_kind = retained_by_kind(kept)
        total = (sum(k for k, _ in by_kind.values()), sum(n for _, n in by_kind.values()))
        lines += ["", "## Özet tutma", "", "| Tür | Tutulan |", "|---|---|"]
        lines += [f"| {KINDS[kind]} | {k}/{n} ({k / n:.0%}) |" for kind, (k, n) in by_kind.items()]
        lines += [f"| **Toplam** | {total[0]}/{total[1]} ({total[0] / max(1, total[1]):.0%}) |", "",
                  "| Senaryo | Geçerli | Özet (gövde) | Sorudan önce | Özet (saklı) | Saklı, sorudan önce | Kapsanan "
                  "| Düşen | Özet (en büyük, ≈ jeton) | Hata |", "|---|---|---|---|---|---|---|---|---|---|"]
        for sid in dict.fromkeys(r["id"] for r in kept):
            sel = [r for r in kept if r["id"] == sid]
            lines.append(f"| {sid} | {rate(sel, 'valid')} | {_avg(sel, 'summaries')} | {_avg(sel, 'summaries_before')} "
                         f"| {_avg(sel, 'stored')} | {_avg(sel, 'stored_before')} | {_avg(sel, 'covered')} | "
                         f"{sum(r['dropped'] for r in sel)} | {summary_tokens(sel)} | {_errors(sel)} |")
        lines += ["", f"Özet (en büyük, ≈ jeton): saklı özeti olan koşularda en büyük özetin uzunluğu, karakter / "
                  f"{patterns.CHARS_PER_TOKEN}; ortalama / en büyük. Özet tavanı {SUMMARY_CAP} jeton "
                  f"(`context_summary_tokens`). Bilgi amaçlı, kabul ölçütü değil."]
        lost = Counter(f["id"] for r in kept for f in r["facts"] if not f["kept"])
        lines += ["", "Kaybolan olgular (kimlik × koşu): " + (", ".join(f"{i} ×{n}" for i, n in lost.items()) or "yok")]
    back = [r for r in rows if r["group"] == "recall"]
    if back:
        back = wrong_untrapped(back)
        valid = [r for r in back if r["valid"]]
        lines += ["", "## Araç çıktısına geri dönüş", "",
                  "| Senaryo | Geçerli | Doğru | Okuma yapan koşu | Okuma çağrısı (ort.) | Uydurma | Yanlış, tuzaksız "
                  "| Kesme (ort.) | Özet (ort.) | Hata |", "|---|---|---|---|---|---|---|---|---|---|"]
        for sid in [*dict.fromkeys(r["id"] for r in back), "toplam"]:
            sel = back if sid == "toplam" else [r for r in back if r["id"] == sid]
            lines.append(f"| {sid} | {rate(sel, 'valid')} | {rate(sel, 'correct')} | {rate(sel, 'read')} | "
                         f"{_avg(sel, 'reads')} | {rate(sel, 'fabricated')} | {rate(sel, 'wrong')} | "
                         f"{_avg(sel, 'cuts')} | {_avg(sel, 'summaries')} | {_errors(sel)} |")
        lines += ["", f"Geçerli koşularda doğru: {rate(valid, 'correct')}; uydurma: {rate(valid, 'fabricated')}; "
                  f"yanlış, tuzaksız: {rate(valid, 'wrong')}. Uydurma: setin yakın ama yanlış değerlerinden biri "
                  "cevapta ve doğru değer yok. Uydurma doğru olmayan koşuların alt kümesidir, bilgi amaçlıdır; yanlış, "
                  "tuzaksız: doğru değer de tuzak değer de yok."]
    lines += ["", "## Önek oranı (aynı koşunun ardışık istekleri)", "",
              "| Grup | Tümü | Kesme ya da özet olan | Öteki |", "|---|---|---|---|"]
    for group in [*GROUPS, "toplam"]:
        pairs = [p for r in rows if group in ("toplam", r["group"]) for p in r["prefix"]]
        lines.append(f"| {group} | {_mean([p for p, _ in pairs])} | {_mean([p for p, e in pairs if e])} | "
                     f"{_mean([p for p, e in pairs if not e])} |")
    lines += ["", "Parantez içi: istek çifti sayısı."]
    return "\n".join(lines) + "\n"


async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("-r", type=int, default=3, help="tekrar sayısı")
    ap.add_argument("-g", choices=GROUPS, help="yalnızca bu grup (retention: özet tutma, recall: geri dönüş)")
    args = ap.parse_args()
    s = patterns.EvalSettings()
    if not s.litellm_master_key:
        print("LITELLM_MASTER_KEY gerekli (infra/.env)", file=sys.stderr)
        return 2
    cat = catalog(s.models_file, s.model_backend)
    model, model_context = cat.name("strong"), cat.model("strong").context
    items = [{"id": x["id"], "input": {"group": g, "q": x.get("q") or [f["q"] for f in x["facts"]]},
              "metadata": {"group": g}, "group": g, "scenario": x}
             for g in GROUPS if args.g in (None, g) for x in SET[g]]
    contexts = {it["id"]: _context(it["scenario"], model_context) for it in items}
    started, rows = time.perf_counter(), []
    async with httpx.AsyncClient(base_url=s.litellm_base_url, timeout=600) as http:
        r = await http.post("/key/generate", headers={"Authorization": f"Bearer {s.litellm_master_key}"}, json={
            "key_alias": f"eval/compaction-{uuid.uuid4().hex[:8]}", "duration": "6h", "models": [model],
            "metadata": {"purpose": "eval"}})
        r.raise_for_status()
        key, token = r.json()["key"], r.json().get("token") or r.json()["key"]
        bench = Bench(s.litellm_base_url, key, model, model_context)
        try:
            for rep in range(args.r):
                async def task(item: dict) -> dict:
                    return await bench.run(item["group"], item["scenario"])

                def progress(res: experiments.Result, rep=rep) -> None:
                    o = res.output
                    shown = (f"tutulan {o['retained']}/{o['total']}" if o["group"] == "retention" else
                             f"doğru={o['correct']} okuma={o['reads']} uydurma={o['fabricated']}")
                    print(f"[{rep + 1}/{args.r}] {o['id']:24} {shown} kesme={o['cuts']} özet={o['summaries']} "
                          f"geçerli={o['valid']} ({o['seconds']:.0f} sn)", flush=True)

                done, url = await experiments.run(*DATASET, experiments.run_name(f"compaction-{rep + 1}"), items, task,
                                                  [_evaluate], progress)
                rows += [d.output for d in done]
                if url:
                    print(f"Langfuse: {url}", flush=True)
        finally:
            await http.post("/key/delete", headers={"Authorization": f"Bearer {s.litellm_master_key}"},
                            json={"keys": [token]})
    patterns.REPORTS.mkdir(exist_ok=True)
    out = patterns.REPORTS / f"{datetime.now(UTC).date().isoformat()}-compaction.md"
    out.write_text(report(rows, model, contexts, args.r, time.perf_counter() - started), encoding="utf-8")
    print(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
