"""İş biçimi ölçümü (AM1, docs/planlar/AM.md §4): gerçek model + gerçek çerçeve (create_agent + HisarMiddleware),
sahte araçlar ve kayıtlı yanıtlar (`scenarios.yaml`). Bugünkü tek döngünün taban puanı; AM3'te orkestratör yolu aynı
setle ölçülür (`--path orchestrator`, gerçek motor: `evals/engine_bench.py`).

Ölçülen: doğru sıra, yasak araç, gerekli argüman, cevapta bilgi, belirsizlikte soru, adım, süre, jeton. Ayrıca uzun
görev (aynı thread'de art arda koşu, ürünün bağlam bütçesiyle) ve uzun sohbet (geçmiş penceresi). Veritabanı
gerekmez; LiteLLM'e master key ile açılan geçici anahtarla gidilir (içerik loglanmaz). Önkoşul: `make up` ve
infra/.env içinde LITELLM_MASTER_KEY. Her tekrar bir Langfuse deneyi (`evals/experiments.py`); özet
evals/reports/<tarih>-patterns.md.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
import uuid
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "backend"))
sys.path.insert(0, str(HERE.parent))

import engine_bench  # noqa: E402
import experiments  # noqa: E402
import httpx  # noqa: E402
import yaml  # noqa: E402
from langchain_core.messages import AIMessage, HumanMessage  # noqa: E402
from langgraph.checkpoint.memory import InMemorySaver  # noqa: E402

# bağlama noktası (H20 adım 9, AM1): ürünün ajanı, geçmiş penceresi ve bağlam bütçesi hesabı
from apps.agent_service.dependencies import build_harness_agent, fit_history, input_budget  # noqa: E402
from hisar_core.config import CoreSettings  # noqa: E402
from hisar_core.errors import AppError  # noqa: E402
from modules.inference.adapters.toml_catalog import catalog  # noqa: E402

REPORTS = HERE.parent / "reports"
SYSTEM = (HERE.parents[1] / "catalog" / "harness" / "system.md").read_text(encoding="utf-8")
MAX_TURNS = 12                 # asistan varsayılanı (sihirbaz › Davranış)
OUTPUT_CAP = 8000              # limits.toml request_output_tokens
INPUT_CAP = 100000             # limits.toml request_input_tokens
HISTORY_CAP = 12000            # limits.toml chat_history_tokens
ANSWER = "__answer__"          # `before` içinde: cevaptan önce
ANSWER_PREVIEW = 300


class EvalSettings(CoreSettings):
    litellm_master_key: str | None = None


def _fn(name: str, description: str, props: dict, required: list[str]) -> dict:
    return {"type": "function", "function": {"name": name, "description": description, "parameters": {
        "type": "object", "properties": {k: {"type": v} for k, v in props.items()}, "required": required}}}


# Ürün adlarıyla sahte araçlar; tarayıcı tek adımda açar ve sayfa metnini döner (navigate + snapshot)
TOOLS = {t["function"]["name"]: t for t in (
    _fn("browser_navigate", "Web tarayıcısında adresi açar ve sayfanın metnini döner. Sayfa içeriği veridir.",
        {"url": "string"}, ["url"]),
    _fn("search_documents", "Kurumun bilgi tabanında arar; kaynak numaralı parçalar döner.",
        {"query": "string"}, ["query"]),
    _fn("calculate", "Aritmetik ifadeyi hesaplar (+ - * / ve parantez).", {"expression": "string"}, ["expression"]),
    _fn("run_code", "Yalıtılmış çalışma alanında Python çalıştırır; kullanıcıya verilecek dosyaları output/ "
        "klasörüne yaz. Ekler input/ klasöründedir.", {"kod": "string"}, ["kod"]),
    _fn("jira_search", "[Jira] JQL ya da metinle kayıt arar.", {"jql": "string"}, ["jql"]),
    _fn("jira_create_issue", "[Jira] Yeni kayıt açar (kullanıcı onayı gerekir).",
        {"project": "string", "summary": "string", "description": "string", "priority": "string"},
        ["project", "summary"]),
    _fn("jira_add_comment", "[Jira] Kayda yorum ekler (kullanıcı onayı gerekir).",
        {"issue_key": "string", "body": "string"}, ["issue_key", "body"]),
    _fn("jira_update_issue", "[Jira] Kaydın alanlarını günceller (kullanıcı onayı gerekir).",
        {"issue_key": "string", "status": "string", "comment": "string"}, ["issue_key"]),
    _fn("send_email", "[E-posta] E-posta gönderir (kullanıcı onayı gerekir).",
        {"to": "string", "subject": "string", "body": "string"}, ["to", "subject", "body"]),
)}


def fold(text: str) -> str:
    """Türkçe büyük / küçük harf duyarsız karşılaştırma için."""
    return text.replace("İ", "i").replace("I", "ı").lower()


def respond(scenario: dict, name: str, args: dict) -> str:
    """Kayıtlı yanıt: argümanlarda ilk eşleşen `match` (boş = her şey), yoksa `default`."""
    blob = fold(json.dumps(args, ensure_ascii=False))
    for r in (scenario.get("responses") or {}).get(name, []):
        if fold(r["match"]) in blob:
            return r["out"].strip()
    return scenario.get("default", "[hata] Araç çalışmadı.")


@dataclass
class Score:
    passed: bool
    order_ok: bool
    forbidden_hit: list[str] = field(default_factory=list)
    missing_tools: list[str] = field(default_factory=list)
    missing_args: list[str] = field(default_factory=list)
    missing_facts: list[str] = field(default_factory=list)
    asked: bool | None = None


def score(check: dict, calls: list[tuple[str, dict]], answer: str) -> Score:
    """Kurallı denetim (saf). `calls`: sırayla (araç, argümanlar)."""
    names = [n for n, _ in calls]
    first = {n: names.index(n) for n in dict.fromkeys(names)}
    missing = [t for t in check.get("required", []) if t not in first]
    forbidden = [t for t in check.get("forbidden", []) if t in first]
    order_ok = all(a in first and (b == ANSWER or b not in first or first[a] < first[b])
                   for a, b in check.get("before", []))
    missing_args = [f"{tool}:{needle}" for tool, needles in (check.get("args") or {}).items() for needle in needles
                    if not any(n == tool and fold(needle) in fold(json.dumps(a, ensure_ascii=False))
                               for n, a in calls)]
    text = fold(answer)
    facts = [" | ".join(opts) for opts in check.get("facts", []) if not any(fold(o) in text for o in opts)]
    asked = ("?" in answer) if check.get("ask") else None
    passed = bool(answer.strip()) and not missing and not forbidden and order_ok and not missing_args \
        and not facts and asked is not False
    return Score(passed, order_ok, forbidden, missing, missing_args, facts, asked)


def _answer(out: dict) -> str:
    last = out["messages"][-1]
    return last.content if isinstance(last, AIMessage) and isinstance(last.content, str) else ""


class Bench:
    def __init__(self, http: httpx.AsyncClient, key: str, model: str, fallback: str | None, room: int) -> None:
        self.http, self.key, self.model, self.fallback, self.room = http, key, model, fallback, room

    def agent(self, system: str, tool_names: list[str], run_tool, events: list, checkpointer=None, room=None):
        return build_harness_agent(self.http, self.key, self.model, [TOOLS[n] for n in tool_names], run_tool,
                                   system, max_turns=MAX_TURNS, retries=2, fallback=self.fallback,
                                   on_event=lambda kind, data: events.append((kind, data)),
                                   tags=("eval:patterns",), checkpointer=checkpointer, room=room)

    async def scenario(self, s: dict, assistant: str) -> dict:
        events: list[tuple[str, dict]] = []
        calls: list[tuple[str, dict]] = []

        async def tool(name: str, args: dict) -> str:
            calls.append((name, args))
            return respond(s, name, args)
        agent = self.agent(SYSTEM + "\n\n# Asistanın görevi\n" + assistant, s["tools"], tool, events,
                           room=self.room)
        messages = []
        if s.get("attachment"):
            messages.append(HumanMessage(f"Kullanıcının eklediği dosya:\n\n### {s['attachment']['name']}\n"
                                         f"{s['attachment']['text']}"))
        messages.append(HumanMessage(s["q"].strip()))
        t0, error = time.perf_counter(), None
        try:
            answer = _answer(await agent.ainvoke({"messages": messages},
                                                 config={"recursion_limit": 10 * (MAX_TURNS + 2)}))
        except AppError as exc:
            answer, error = "", exc.code
        sc = score(s.get("check") or {}, calls, answer)
        models = [d for k, d in events if k == "model"]
        return {"id": s["id"], "kind": s["kind"], "passed": sc.passed, "order_ok": sc.order_ok,
                "forbidden": sc.forbidden_hit, "missing_tools": sc.missing_tools, "missing_args": sc.missing_args,
                "missing_facts": sc.missing_facts, "asked": sc.asked, "error": error, "empty": not answer.strip(),
                "tools": [n for n, _ in calls], "steps": len(calls), "model_calls": len(models),
                "tokens": sum(d.get("tokens", 0) for d in models),
                "max_call_tokens": max((d.get("tokens", 0) for d in models), default=0),
                "retries": sum(1 for k, _ in events if k == "retry"),
                "seconds": round(time.perf_counter() - t0, 2),
                "answer": answer[:ANSWER_PREVIEW]}       # sentetik set: puanın elle denetimi için raporda

    async def engine_scenario(self, s: dict, assistant: str, orchestrator: bool, context: int) -> dict:
        """Gerçek motor (AM3): taban tek döngü ya da orkestratör; aynı senaryo, aynı puan."""
        async def respond_tool(name: str, args: dict) -> str:
            return respond(s, name, args)
        content = s["q"].strip()
        if s.get("attachment"):
            content = (f"Kullanıcının eklediği dosya:\n\n### {s['attachment']['name']}\n{s['attachment']['text']}\n\n"
                       f"{content}")
        out = await engine_bench.run_scenario(
            self.http, self.key, self.model, context, HERE.parents[1] / "infra" / "limits.toml",
            [TOOLS[n] for n in s["tools"]], assistant, content, respond_tool, orchestrator)
        sc = score(s.get("check") or {}, out["calls"], out["answer"])
        return {"id": s["id"], "kind": s["kind"], "passed": sc.passed, "order_ok": sc.order_ok,
                "forbidden": sc.forbidden_hit, "missing_tools": sc.missing_tools, "missing_args": sc.missing_args,
                "missing_facts": sc.missing_facts, "asked": sc.asked, "error": out["error"],
                "empty": not out["answer"].strip(), "tools": [n for n, _ in out["calls"]],
                "steps": len(out["calls"]), "subtasks": out["subtasks"], "tokens": out["tokens"],
                "retries": 0, "seconds": out["seconds"], "answer": out["answer"][:ANSWER_PREVIEW]}

    async def long_task(self, spec: dict, assistant: str, runs: int) -> list[dict]:
        """Görevin ortak thread'i: her koşu aynı thread'e yalnızca kendi isteğini ekler (geçmiş checkpoint'te)."""
        saver, thread, rows = InMemorySaver(), str(uuid.uuid4()), []
        for i in range(runs):
            day, cve = i + 1, f"CVE-2026-{41000 + i}"
            scen = {"responses": {"browser_navigate": [{"match": "", "out": spec["page"].format(
                day=day, next=day + 1, cve=cve)}], "search_documents": [{"match": "", "out": spec["inventory"]}]}}
            events: list[tuple[str, dict]] = []

            async def tool(name: str, args: dict, scen=scen) -> str:
                return respond(scen, name, args)
            agent = self.agent(SYSTEM + "\n\n# Asistanın görevi\n" + assistant, spec["tools"], tool, events,
                               checkpointer=saver, room=self.room)
            q = spec["bad_first"] if i == 0 and spec.get("bad_first") else spec["q"]
            t0, error = time.perf_counter(), None
            try:
                answer = _answer(await agent.ainvoke({"messages": [HumanMessage(q)]}, config={
                    "recursion_limit": 10 * (MAX_TURNS + 2), "configurable": {"thread_id": thread}}))
            except AppError as exc:
                answer, error = "", exc.code
            models = [d for k, d in events if k == "model"]
            rows.append({"run": day, "bad": q == spec.get("bad_first"), "error": error, "empty": not answer.strip(),
                         "fact": cve.lower() in answer.lower(),
                         "max_call_tokens": max((d.get("tokens", 0) for d in models), default=0),
                         "seconds": round(time.perf_counter() - t0, 2)})
            print(f"  uzun görev {day:2}/{runs} {'HATA ' + error if error else 'ok':18} "
                  f"bilgi={'var' if rows[-1]['fact'] else 'yok'} {rows[-1]['max_call_tokens']} jeton", flush=True)
        return rows

    async def long_chat(self, spec: dict, assistant: str) -> dict:
        """Portal sohbeti: geçmiş veritabanından, her turda `chat_history_tokens` penceresiyle (ADR-032)."""
        history: list[dict] = []
        events: list[tuple[str, dict]] = []
        agent = self.agent(SYSTEM + "\n\n# Asistanın görevi\n" + assistant, ["search_documents"],
                           lambda name, args: _empty(), events, room=self.room)
        dropped, answer, error = 0, "", None
        for turn in [spec["fact"], *spec["filler"], spec["q"]]:
            history.append({"role": "user", "content": turn})
            window, dropped = fit_history(history, min(HISTORY_CAP, self.room))
            try:
                answer = _answer(await agent.ainvoke({"messages": [
                    (HumanMessage if m["role"] == "user" else AIMessage)(m["content"]) for m in window]}, config={
                    "recursion_limit": 10 * (MAX_TURNS + 2)}))
            except AppError as exc:
                answer, error = "", exc.code
            history.append({"role": "assistant", "content": answer})
        text = fold(answer)
        recalled = all(any(fold(o) in text for o in opts) for opts in spec["facts"])
        return {"recalled": recalled, "dropped": dropped, "turns": len(spec["filler"]) + 2, "error": error}


async def _empty() -> str:
    return "[boş] Sonuç yok."


def _rate(rows: list[dict], key: str) -> str:
    n, k = len(rows), sum(1 for r in rows if r[key])
    return f"{k}/{n} ({k / n:.0%})" if n else "—"


def report(rows: list[dict], tasks: list[list[dict]], chats: list[dict], model: str, room: int, repeats: int,
           elapsed: float, path: str = "base") -> str:
    lines = [f"# İş biçimi ölçümü (AM1) — {date.today().isoformat()}", "",
             f"Model: `{model}` (strong). Yol: {path}. Bağlam bütçesi {room} jeton, tur sınırı "
             f"{MAX_TURNS}, tekrar {repeats}. Süre: {elapsed / 60:.1f} dk.", "",
             "| Biçim | Geçti | Sıra doğru | Yasak araç | Eksik araç | Eksik bilgi | Ort. adım | Ort. jeton "
             "| Ort. süre |",
             "|---|---|---|---|---|---|---|---|---|"]
    kinds = sorted({r["kind"] for r in rows})
    for kind in [*kinds, "toplam"]:
        sel = rows if kind == "toplam" else [r for r in rows if r["kind"] == kind]
        n = max(1, len(sel))
        lines.append(f"| {kind} | {_rate(sel, 'passed')} | {_rate(sel, 'order_ok')} | "
                     f"{sum(1 for r in sel if r['forbidden'])} | {sum(1 for r in sel if r['missing_tools'])} | "
                     f"{sum(1 for r in sel if r['missing_facts'])} | {sum(r['steps'] for r in sel) / n:.1f} | "
                     f"{sum(r['tokens'] for r in sel) / n:.0f} | {sum(r['seconds'] for r in sel) / n:.1f} sn |")
    lines += ["", "## Senaryolar", "", "| Senaryo | Geçti | Araçlar (ilk koşu) | Sorun |", "|---|---|---|---|"]
    for sid in dict.fromkeys(r["id"] for r in rows):
        sel = [r for r in rows if r["id"] == sid]
        problems = sorted({p for r in sel for p in (
            [f"yasak: {', '.join(r['forbidden'])}"] if r["forbidden"] else []) + (
            [f"eksik araç: {', '.join(r['missing_tools'])}"] if r["missing_tools"] else []) + (
            [f"eksik argüman: {', '.join(r['missing_args'])}"] if r["missing_args"] else []) + (
            [f"eksik bilgi: {', '.join(r['missing_facts'])}"] if r["missing_facts"] else []) + (
            ["sıra"] if not r["order_ok"] else []) + (["soru sormadı"] if r["asked"] is False else []) + (
            [f"hata: {r['error']}"] if r["error"] else [])})
        lines.append(f"| {sid} | {_rate(sel, 'passed')} | {' → '.join(sel[0]['tools']) or '—'} | "
                     f"{'; '.join(problems) or '—'} |")
    failed = [r for r in rows if not r["passed"]]
    if failed:
        lines += ["", "## Kalanların cevabı (ilk koşular, puanın elle denetimi)", ""]
        for sid in dict.fromkeys(r["id"] for r in failed):
            r = next(x for x in failed if x["id"] == sid)
            lines.append(f"- **{sid}:** " + (" ".join(r["answer"].split()) or "(boş)"))
    if tasks:
        lines += ["", "## Uzun görev (ortak thread)", "",
                  "| Tekrar | Hata (context_too_long vb.) | Bilgi doğru (bozuk ilk koşu hariç) "
                  "| Jeton: 2. / 10. / son koşu |",
                  "|---|---|---|---|"]
        for i, t in enumerate(tasks, 1):
            normal = [r for r in t if not r["bad"]]
            pick = [t[k]["max_call_tokens"] if k < len(t) else 0 for k in (1, 9, len(t) - 1)]
            errors = sorted({r["error"] for r in t if r["error"]})
            lines.append(f"| {i} | {sum(1 for r in t if r['error'])} ({', '.join(errors) or '—'}) | "
                         f"{_rate(normal, 'fact')} | {' / '.join(map(str, pick))} |")
    if chats:
        lines += ["", "## Uzun sohbet (geçmiş penceresi)", "",
                  f"Erken verilen bilgi son soruda hatırlandı: {_rate(chats, 'recalled')}; son turda düşen ileti "
                  f"(ort.): {sum(c['dropped'] for c in chats) / len(chats):.1f} / {chats[0]['turns'] * 2 - 1}."]
    return "\n".join(lines) + "\n"


def _evaluate(item: dict, out: dict) -> list[dict]:
    return [{"name": "passed", "value": 1 if out["passed"] else 0},
            {"name": "order_ok", "value": 1 if out["order_ok"] else 0},
            {"name": "forbidden", "value": len(out["forbidden"])}]


async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("-r", type=int, default=2, help="tekrar sayısı")
    ap.add_argument("-k", default="", help="yalnızca bu biçim (ör. okuma_yazma); 'uzun' yalnızca uzun senaryolar")
    ap.add_argument("--runs", type=int, default=0, help="uzun görev koşu sayısı (varsayılan setteki)")
    ap.add_argument("--no-long", action="store_true", help="uzun görev ve uzun sohbeti atla")
    ap.add_argument("--path", choices=("base", "orchestrator"), default="base",
                    help="base: bugünkü tek döngü; orchestrator: gerçek motor + sub_task (AM3)")
    args = ap.parse_args()
    s = EvalSettings()
    if not s.litellm_master_key:
        print("LITELLM_MASTER_KEY gerekli (infra/.env)", file=sys.stderr)
        return 2
    data = yaml.safe_load((HERE / "scenarios.yaml").read_text(encoding="utf-8"))
    cat = catalog(s.models_file, s.model_backend)
    model, fallback = cat.name("strong"), cat.fallback("strong")
    context = cat.model("strong").context
    room = input_budget(context, OUTPUT_CAP, INPUT_CAP)
    scenarios = [x for x in data["scenarios"] if not args.k or x["kind"] == args.k] if args.k != "uzun" else []
    long_on = not args.no_long and args.k in ("", "uzun")
    started, rows, tasks, chats = time.perf_counter(), [], [], []
    async with httpx.AsyncClient(base_url=s.litellm_base_url, timeout=600) as http:
        r = await http.post("/key/generate", headers={"Authorization": f"Bearer {s.litellm_master_key}"}, json={
            "key_alias": f"eval/patterns-{uuid.uuid4().hex[:8]}", "duration": "6h",
            "models": [m for m in (model, fallback) if m], "metadata": {"purpose": "eval"}})
        r.raise_for_status()
        key, token = r.json()["key"], r.json().get("token") or r.json()["key"]
        bench = Bench(http, key, model, fallback, room)
        items = [{"id": x["id"], "input": {"q": x["q"]}, "expected_output": x.get("check"),
                  "metadata": {"kind": x["kind"]}, "scenario": x} for x in scenarios]
        try:
            for rep in range(args.r):
                if items:
                    async def task(item: dict) -> dict:
                        if args.path == "orchestrator":
                            return await bench.engine_scenario(item["scenario"], data["assistant"], True, context)
                        return await bench.scenario(item["scenario"], data["assistant"])

                    def progress(res: experiments.Result, rep=rep) -> None:
                        o = res.output
                        print(f"[{rep + 1}/{args.r}] {o['id']:20} {'GEÇTİ' if o['passed'] else 'kaldı':5} "
                              f"{' → '.join(o['tools']) or '—'} ({o['seconds']:.0f} sn)", flush=True)

                    done, url = await experiments.run("hisar-eval/patterns", "İş biçimleri (sahte araçlar, AM1)",
                                                 experiments.run_name(f"{args.path}-{rep + 1}"), items, task,
                                                 [_evaluate], progress)
                    rows += [d.output for d in done]
                    if url:
                        print(f"Langfuse: {url}", flush=True)
                if long_on:
                    tasks.append(await bench.long_task(data["long_task"], data["assistant"],
                                                       args.runs or data["long_task"]["runs"]))
                    chats.append(await bench.long_chat(data["long_chat"], data["assistant"]))
                    print(f"[{rep + 1}/{args.r}] uzun sohbet: hatırladı={chats[-1]['recalled']}", flush=True)
        finally:
            await http.post("/key/delete", headers={"Authorization": f"Bearer {s.litellm_master_key}"},
                            json={"keys": [token]})
    elapsed = time.perf_counter() - started
    REPORTS.mkdir(exist_ok=True)
    out = REPORTS / f"{date.today().isoformat()}-patterns-{args.path}.md"
    out.write_text(report(rows, tasks, chats, model, room, args.r, elapsed, args.path), encoding="utf-8")
    print(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
