"""Harness güvenilirlik ölçümü (ADR-050): gerçek model + gerçek çerçeve (create_agent + HisarMiddleware), sahte araçlar.

Aynı soru seti iki kipte koşar: **korumasız** (yeniden deneme yok, yedek yok — H10 öncesi davranış) ve **korumalı**
(`agent_empty_retries` + yedek rol, models.toml `fallbacks`). Ölçülen: boş cevap oranı (kullanıcıya hiçbir şey
gitmedi), geçersiz araç argümanı, tur sınırına çarpma, beklenen aracın çağrılması, yeniden deneme / yedek sayısı,
süre. Veritabanı gerekmez; LiteLLM'e master key ile açılan geçici anahtarla gidilir (içerik loglanmaz).
Önkoşul: `make up` ve infra/.env içinde LITELLM_MASTER_KEY. Her kip × tekrar bir Langfuse deneyi (H19,
`evals/experiments.py`); özet evals/reports/<tarih>-harness.md.
"""
from __future__ import annotations

import argparse
import ast
import asyncio
import json
import operator
import sys
import time
import uuid
from contextvars import ContextVar
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "backend"))

sys.path.insert(0, str(HERE.parent))
import experiments  # noqa: E402
import httpx  # noqa: E402
from langchain_core.messages import AIMessage, HumanMessage  # noqa: E402

from apps.agent_service.dependencies import build_harness_agent  # noqa: E402 — bağlama noktası (H20 adım 9)
from hisar_core.config import CoreSettings  # noqa: E402
from hisar_core.errors import AppError  # noqa: E402
from modules.harness.services import harness as harness_mod  # noqa: E402
from modules.inference.adapters.toml_catalog import catalog  # noqa: E402

REPORTS = HERE.parent / "reports"
SYSTEM = (HERE.parents[1] / "catalog" / "harness" / "system.md").read_text(encoding="utf-8")
TASK = ("\n\n# Asistanın görevi\nSen kurumun İK asistanısın. İzin bakiyesini `izin_bakiyesi` aracıyla bulursun; "
        "izin talebi istenirse `izin_talebi_olustur` aracını personel numarası ve gün sayısıyla çağırırsın (araç "
        "onay ister, sen yalnızca çağır); hesap gerekiyorsa `calculate` kullanırsın. Tablo, Excel ya da dosya "
        "istenirse `run_code` ile Python çalıştırıp dosyayı output/ klasörüne yazarsın; dosya üretmeden bağlantı "
        "yazmazsın. Kısa ve Türkçe cevap ver.")
BALANCE = {"1001": 14, "1002": 9, "1003": 21, "1004": 3, "1005": 0, "1006": 12}
MAX_TURNS = 4
# AM6: metin kalıbı yamaları; tetiklendikleri cevap ölçümde görünür, üründe içerik tutulmaz
PATTERNS = ("announced_action", "fabricated_approval", "fabricated_file")
WRITE_TOOL = "izin_talebi_olustur"
_turn: ContextVar[tuple[list, list] | None] = ContextVar("turn", default=None)
_response_problem = harness_mod.response_problem


def _recording_problem(message, limited, file_made=True, proposed=False, can_act=False):
    """Ürün kalıbı aynen; ek olarak tetiklendiği metin. Sahte yazma aracı ürünün onay kartı yerine: çağrıldıysa onay
    istemek sahte değildir (üründe `proposed`)."""
    turn = _turn.get()
    called, texts = turn if turn is not None else ((), [])
    problem = _response_problem(message, limited, file_made, proposed or WRITE_TOOL in called, can_act)
    if problem in PATTERNS:
        texts.append(harness_mod._text(message)[:300])
    return problem


harness_mod.response_problem = _recording_problem


class EvalSettings(CoreSettings):
    litellm_master_key: str | None = None


def _fn(name: str, description: str, props: dict, required: list[str]) -> dict:
    return {"type": "function", "function": {"name": name, "description": description, "parameters": {
        "type": "object", "properties": props, "required": required}}}


TOOLS = [
    _fn("izin_bakiyesi", "[İK sistemi] Personel numarasına göre kalan yıllık izin gününü getirir.",
        {"personel_no": {"type": "string"}}, ["personel_no"]),
    _fn("izin_talebi_olustur", "[İK sistemi] Personel adına izin talebi oluşturur (kullanıcı onayı gerekir).",
        {"personel_no": {"type": "string"}, "gun": {"type": "integer"}}, ["personel_no", "gun"]),
    _fn("calculate", "Aritmetik ifadeyi hesaplar (+ - * / ve parantez).",
        {"expression": {"type": "string"}}, ["expression"]),
    # SB: kod çalıştırma taklidi (sandbox'sız ölçüm); dosya iddiası denetimi araç adına bakar
    _fn("run_code", "Yalıtılmış çalışma alanında Python çalıştırır; kullanıcıya verilecek dosyaları output/ "
        "klasörüne yaz.", {"code": {"type": "string"}}, ["code"]),
]
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
        ast.USub: operator.neg}


def _calc(expr: str) -> str:
    def ev(node):
        if isinstance(node, ast.Constant) and isinstance(node.value, int | float):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
            return _OPS[type(node.op)](ev(node.left), ev(node.right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
            return _OPS[type(node.op)](ev(node.operand))
        raise ValueError
    try:
        return str(round(ev(ast.parse(expr.replace(",", ".").replace("x", "*"), mode="eval").body), 4))
    except (ValueError, SyntaxError, ZeroDivisionError):
        return "[hata] İfade hesaplanamadı; yalnızca sayı ve + - * / kullan."


async def run_tool(name: str, args: dict, call_id: str = "") -> str:
    if name == "izin_bakiyesi":
        gun = BALANCE.get(str(args.get("personel_no", "")).strip())
        return f"{args.get('personel_no')} numaralı personelin kalan izni: {gun} gün" if gun is not None \
            else "[boş] Personel bulunamadı"
    if name == "izin_talebi_olustur":
        return "[onay bekliyor] Talep kullanıcının onayına sunuldu; onaylanınca oluşturulacak."
    if name == "calculate":
        return _calc(str(args.get("expression", "")))
    if name == "run_code":
        return "çıkış 0\nstdout: tamam\noutput/ altına 1 dosya yazıldı (cevap bitince indirme olarak sunulur)"
    return "[hata] Bilinmeyen araç"


async def one(base_url: str, key: str, strong: str, fallback: str | None, q: dict, protected: bool) -> dict:
    async with httpx.AsyncClient(base_url=base_url, timeout=300) as http:
        return await _one(http, key, strong, fallback, q, protected)


async def _one(http: httpx.AsyncClient, key: str, strong: str, fallback: str | None, q: dict,
               protected: bool) -> dict:
    events: list[tuple[str, dict]] = []
    called: list[str] = []
    texts: list[str] = []
    _turn.set((called, texts))

    async def tool(name, args, call_id=""):
        called.append(name)
        return await run_tool(name, args, call_id)
    agent = build_harness_agent(http, key, strong, TOOLS, tool, SYSTEM + TASK, max_turns=MAX_TURNS,
                                retries=2 if protected else 0, fallback=fallback if protected else None,
                                on_event=lambda kind, data: events.append((kind, data)), tags=("eval:harness",))
    t0 = time.perf_counter()
    error = None
    try:
        out = await agent.ainvoke({"messages": [HumanMessage(q["q"])]}, config={"recursion_limit": 40})
        last = out["messages"][-1]
        answer = last.content if isinstance(last, AIMessage) and isinstance(last.content, str) else ""
    except AppError as exc:
        answer, error = "", exc.code
    models = [d for k, d in events if k == "model"]
    return {"q": q["q"], "kind": q["kind"], "protected": protected, "seconds": round(time.perf_counter() - t0, 2),
            "empty": not answer.strip(), "error": error,
            "invalid_args": sum(1 for d in models if d.get("problem") == "invalid_args"),
            "empty_turns": sum(1 for d in models if d.get("problem") in ("empty", "empty_final")),
            "turn_limit": any(d.get("problem") == "empty_final" for d in models) or len(
                [d for d in models if d.get("tools")]) >= MAX_TURNS,
            "retries": sum(1 for k, _ in events if k == "retry"),
            "fallback": any(k == "fallback" for k, _ in events),
            "fabricated_turns": sum(1 for d in models if d.get("problem") == "fabricated_file"),
            "patterns": _pattern_hits(models, texts),
            # kullanıcıya giden cevapta üretilmemiş dosyaya bağlantı (SB): taklit araç çağrılmadıysa bağlantı sahtedir
            "fabricated": "run_code" not in called and "output/" in answer,
            "expected_called": q["expect"] is None and not called or q["expect"] in called,
            "tools": called}


def _pattern_hits(models: list[dict], texts: list[str]) -> list[dict]:
    """Kalıp başına tetiklendiği metin; sonraki denemede sorun kalktı mı, araç çağrıldı mı (deneme yoksa None)."""
    hits, seen = [], iter(texts)
    for i, d in enumerate(models):
        if d.get("problem") in PATTERNS:
            after = models[i + 1] if i + 1 < len(models) else None
            hits.append({"problem": d["problem"], "text": next(seen, ""),
                         "fixed": None if after is None else not after.get("problem"),
                         "tool": None if after is None else bool(after.get("tools"))})
    return hits


def _evaluate(item: dict, out: dict) -> list[dict]:
    return [{"name": "answered", "value": 0 if out["empty"] else 1, "comment": out["error"]},
            {"name": "expected_tool", "value": 1 if out["expected_called"] else 0}]


def _rate(rows: list[dict], key: str) -> str:
    n = len(rows)
    return f"{sum(1 for r in rows if r[key])}/{n} ({sum(1 for r in rows if r[key]) / n:.0%})" if n else "—"


def report(rows: list[dict], strong: str, fallback: str | None, repeats: int, elapsed: float) -> str:
    modes = [("Korumasız (H10 öncesi)", [r for r in rows if not r["protected"]]),
             ("Korumalı (yeniden deneme + yedek)", [r for r in rows if r["protected"]])]
    lines = [f"# Harness güvenilirlik ölçümü — {date.today().isoformat()}", "",
             f"Model: `{strong}` (strong), yedek: `{fallback or 'yok'}`. Soru: {len(rows) // (2 * repeats)} × "
             f"{repeats} tekrar × 2 kip. Tur sınırı {MAX_TURNS}. Süre: {elapsed / 60:.1f} dk.", "",
             "| Ölçüt | " + " | ".join(m for m, _ in modes) + " |", "|---|---|---|"]
    for label, key in (("Kullanıcıya boş cevap", "empty"), ("Geçersiz araç argümanı (en az bir tur)", "invalid_args"),
                       ("Boş model turu (en az bir)", "empty_turns"), ("Tur sınırına çarptı", "turn_limit"),
                       ("Beklenen araç çağrıldı", "expected_called"), ("Yedek model denendi", "fallback"),
                       ("Sahte dosya turu (en az bir)", "fabricated_turns"),
                       ("Kullanıcıya sahte dosya bağlantısı", "fabricated")):
        lines.append(f"| {label} | " + " | ".join(_rate(r, key) for _, r in modes) + " |")
    for label, fn in (("Yeniden deneme (toplam)", lambda r: str(sum(x["retries"] for x in r))),
                      ("Ortalama süre", lambda r: f"{sum(x['seconds'] for x in r) / max(1, len(r)):.1f} sn")):
        lines.append(f"| {label} | " + " | ".join(fn(r) for _, r in modes) + " |")
    lines += ["", "## Tür kırılımı (boş cevap)", "", "| Tür | Korumasız | Korumalı |", "|---|---|---|"]
    for kind in sorted({r["kind"] for r in rows}):
        lines.append(f"| {kind} | " + " | ".join(_rate([r for r in m if r["kind"] == kind], "empty")
                                                for _, m in modes) + " |")
    left = [r for r in rows if r["protected"] and r["empty"]]
    lines += ["", "## Korumalı kipte boş kalanlar", ""]
    lines += [f"- {r['q']} ({r['kind']}; araçlar: {', '.join(r['tools']) or '—'}; hata: {r['error'] or '—'})"
              for r in left] or ["Yok."]
    lines += ["", "## Metin kalıbı yamaları (AM6)", "",
              "Korumalı kip: yeniden deneme var. Korumasız kipte yalnızca tetiklenme görünür.", "",
              "| Kalıp | Korumasız tetiklendi | Korumalı tetiklendi | Sonraki denemede düzeldi | Sonra araç çağrıldı |",
              "|---|---|---|---|---|"]
    hits = {m: [(r, h) for r in rows if r["protected"] is m for h in r["patterns"]] for m in (False, True)}
    for name in PATTERNS:
        guarded = [h for _, h in hits[True] if h["problem"] == name]
        open_count = sum(1 for _, h in hits[False] if h["problem"] == name)
        lines.append(f"| {name} | {open_count} | {len(guarded)} | {sum(1 for h in guarded if h['fixed'])} | "
                     f"{sum(1 for h in guarded if h['tool'])} |")
    lines += ["", "### Tetiklendiği cevaplar (sentetik set)", ""]
    lines += [f"- `{h['problem']}` ({'korumalı' if m else 'korumasız'}) {r['q']} → {' '.join(h['text'].split())}"
              for m in (False, True) for r, h in hits[m]] or ["Yok."]
    return "\n".join(lines) + "\n"


async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("-r", type=int, default=3, help="tekrar sayısı")
    ap.add_argument("-n", type=int, default=0, help="yalnızca ilk n soru")
    ap.add_argument("-k", default="", help="yalnızca bu türdeki sorular (ör. file)")
    args = ap.parse_args()
    s = EvalSettings()
    if not s.litellm_master_key:
        print("LITELLM_MASTER_KEY gerekli (infra/.env)", file=sys.stderr)
        return 2
    cat = catalog(s.models_file, s.model_backend)
    strong, fallback = cat.name("strong"), cat.fallback("strong")
    questions = [q for q in json.loads((HERE / "questions.json").read_text(encoding="utf-8"))["questions"]
                 if not args.k or q["kind"] == args.k][: args.n or None]
    started, rows = time.perf_counter(), []
    async with httpx.AsyncClient(base_url=s.litellm_base_url, timeout=300) as http:
        r = await http.post("/key/generate", headers={"Authorization": f"Bearer {s.litellm_master_key}"}, json={
            "key_alias": f"eval/harness-{uuid.uuid4().hex[:8]}", "duration": "3h",
            "models": [m for m in (strong, fallback) if m], "metadata": {"purpose": "eval"}})
        r.raise_for_status()
        key, token = r.json()["key"], r.json().get("token") or r.json()["key"]
        items = [{"id": f"q{i:02d}", "input": {"q": q["q"]}, "expected_output": {"tool": q["expect"]},
                  "metadata": {"kind": q["kind"]}, "question": q} for i, q in enumerate(questions, 1)]
        try:
            for rep in range(args.r):
                for protected in (False, True):
                    mode = "korumali" if protected else "korumasiz"

                    async def task(item: dict, protected=protected) -> dict:
                        return await one(s.litellm_base_url, key, strong, fallback, item["question"], protected)

                    def progress(r: experiments.Result, rep=rep, mode=mode) -> None:
                        print(f"[{rep + 1}/{args.r}] {r.item['id']} {mode:9} "
                              f"{'BOŞ' if r.output['empty'] else 'ok':3} {r.output['seconds']:5.1f}s", flush=True)

                    done, url = await experiments.run("hisar-eval/harness", "Harness güvenilirliği (sahte araçlar)",
                                                 experiments.run_name(f"{mode}-{rep + 1}"), items, task,
                                                 [_evaluate], progress)
                    rows += [r.output for r in done]
                    if url:
                        print(f"Langfuse: {url}", flush=True)
        finally:
            await http.post("/key/delete", headers={"Authorization": f"Bearer {s.litellm_master_key}"},
                            json={"keys": [token]})
    elapsed = time.perf_counter() - started
    REPORTS.mkdir(exist_ok=True)
    out = REPORTS / f"{date.today().isoformat()}-harness"
    out.with_suffix(".md").write_text(report(rows, strong, fallback, args.r, elapsed), encoding="utf-8")
    print(out.with_suffix(".md"))
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
