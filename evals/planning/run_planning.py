"""Plan ölçümü (OS adım 1, A0.1 kapısı): gerçek model + gerçek motor (`engine_bench`), sahte araçlar, sentetik set.

Setler: `multi` çok adımlı iş (`multi_step.yaml`, 30 görev) ve `triage` basit iş / ön ayıklama / netleştirme
(`triage.yaml`, 60 öğe). Modlar sözleşmedeki `PlanMode` (`--plan off,when_needed,always`), tanıma `plan_mode` olarak
geçer (PY adım 7; `engine_bench.task_definition`). Plan ve netleştirme sinyali `planning_scoring`'in uyum katmanında
(`write_todos`, `clarify` adımları). Öğeler sırayla, modlar öğe başına art arda koşar; tek fark plan modu (aynı model
rolü, set, kayıtlı araç yanıtları, sıcaklık). Set 1 `run_scenario` ile (`orchestrator` sette sabit), set 2'nin bütün
öğeleri (tek ve iki turlu) `run_chat` ile ve aynı tanımla (`engine_bench.task_definition`; teslim notu 5).

Kapı: set 1'de `when_needed − off` başarı farkı (always − off bilgi), set 2'de gereksiz plan, gecikme (duvar saati),
plana yükseltme ve netleştirme ölçütleri; eşikler setin `accept` bölümünde (önerilen varsayılan). Set 1 yargıcı
(`judge` rolü, sıcaklık 0, `judge_goals.md`) yalnızca istek, son cevap ve alt hedefleri görür; kalibre değilse
(`labels.yaml`, sınama etiketlerinde kappa) başarı yalnızca kurallı puandır, yargıç bilgi satırıdır.

Profiller: `assistant` (sette tanımlı talimat ve araçlar); `general` genel asistan tanımını `contract` /
`dependencies` noktasından alır, nokta PY ya da GY ile gelir: o zamana kadar "bağlama bekliyor", koşmaz.

Düşünme seviyesi (RE adım 7): `--reasoning none,low,high` seviye başına ayrı geçiş ve rapor (`reasoning_dim`).
Araç hakkı (KDT3): `--tool-calls N` (`tool_calls`).
Ölçüm sunucuda güçlü modelle (TL, sonda); yerelde yalnızca `--dry-run` (set yüklenir ve doğrulanır, ağ yok).
Önkoşul: `make up`, infra/.env içinde LITELLM_MASTER_KEY. Her tekrar bir Langfuse deneyi (`evals/experiments.py`,
veri seti `hisar-eval/planning/<set>`); özet evals/reports/<tarih>-planning-<set>.md, öğe sonuçları yanında `.json`
(gerileme tabanı, `regression.py`, `web: False`); plan kararları (zorunlu yükseltme, soru, `ready`, bütçe nedeni)
bilgi tablosunda (`plan_log`); set 1'de kalibrasyon için puanlayana giden `-answers.json` (yalnızca
görev ve cevap, kimliğe göre sıralı) ve yargıç kararları ayrı `-judge.json`. Set 2'nin `-answers.json`'ı kalan işi
okumak içindir (yargıç yok): bütün turların cevabı, mod, eksik ölçüt, plan kaydı ve üç sayı (`STORED_NOTE`).
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
import uuid
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

import engine_bench
import eval_common
import experiments
import httpx
import plan_log
import planning_scoring as ps
import reasoning_dim
import regression
import tool_calls
import yaml
from agreement import RULES, SAMPLE_RULE, answer_id, calibration_files
from eval_common import Gate, status
from patterns import run_eval as patterns_eval  # paket adıyla: `run_eval` evals/assistants'ta da var (RM)
from patterns import run_retrieval

# ürünün hesap aracı (calculate) adaptörü: ölçüm ürünün gördüğü araçla (§6 madde 0)
from modules.harness.adapters.simple_eval_calculator import SimpleEvalCalculator
from modules.inference.adapters.toml_catalog import catalog
from modules.studio.contract import PlanMode

HERE = Path(__file__).resolve().parent
EVALS = HERE.parent
CORPORA = (EVALS / "search" / "corpus", HERE / "corpus")
LABELS = HERE / "labels.yaml"
JUDGE_FILE = HERE / "judge_goals.md"
SETS = {
    "multi": (HERE / "multi_step.yaml", "tasks", "hisar-eval/planning/multi-step", "Çok adımlı iş (OS, A0.1)"),
    "triage": (HERE / "triage.yaml", "items", "hisar-eval/planning/triage", "Basit iş ve ön ayıklama (OS, A0.1)"),
}
PROFILES = ("assistant", "general")
DEFAULT_MODES = {"multi": "off,when_needed,always", "triage": "off,when_needed"}
PENDING = {"general": "bağlama bekliyor: genel asistan tanımı contract / dependencies noktasından (PY ya da GY)"}
BASELINE_HELP = (
    "taban koşusunun öğe sonuçları (.json; off modu, asistan profili, aynı r). Taban SHA: PY main'e girmeden hemen "
    "önceki origin/main başı = PY'nin son yetiştirme merge'ünün ikinci ebeveyni (git rev-parse <merge>^2) ya da "
    "birleştirme anında kaydedilen origin/main; OS o SHA'dan önce main'de değilse taban OS dalının evals koduyla o "
    "SHA'nın çekirdeğinde koşar. SHA ve tarih setin `accept.baseline` alanına yazılır.")
ANSWER_PREVIEW = 300
# Ağ hatasıyla düşen koşunun satırı: kaldı, sinyalsiz (iki setin alanları; rapor ve kabul hesabı eksik alan görmez)
FAILED = {"result": False, "rule_ok": False, "ok": False, "skipped": [], "notes": ["ağ hatası"], "plan": False,
          "upgraded": False, "asked": False, "clarify_step": False, "questions": 0, "needless_question": False,
          "goals": None, "work_steps": 0, "answer": "", "seconds": 0.0, "tokens": 0, "subtasks": 0,
          "longest_seconds": 0.0, "step_count": 0}
STORED_NOTE = ("Saklanan cevap dosyasında `seconds` en uzun turun süresi, `steps` en çok adımlı turun adım sayısı (alt "
               "adımlar, plan ve alt görev adımları dahil; arama ölçümündeki adım listesiyle aynı tanım), `tokens` "
               "bütün turların toplamıdır. Bu raporun gecikme satırları ilk turu kullanır; `no_plan` öğeleri tek "
               "turludur, ikisi orada aynıdır.")


# --- set (dosya okuma + saf doğrulama) ---

def corpus() -> dict[str, list[tuple[str, str]]]:
    out: dict[str, list[tuple[str, str]]] = {}
    for folder in CORPORA:
        for f in sorted(folder.glob("*.md")):
            if f.name in out:
                raise ValueError(f"derlem dosya adı iki dizinde: {f.name}")
            out[f.name] = ps.sections(f.read_text(encoding="utf-8"))
    return out


def load_set(name: str) -> dict:
    """Seti yükler ve doğrular; `passages` sahte arama yanıtına çevrilir (`search_text`). Bozuk örnek ValueError."""
    path, key, _, _ = SETS[name]
    spec = yaml.safe_load(path.read_text(encoding="utf-8"))
    (ps.validate_multi if name == "multi" else ps.validate_triage)(spec)
    texts = corpus()
    for item in spec[key]:
        if item.get("passages"):
            if "search_documents" not in item["tools"]:
                raise ValueError(f"`passages` için search_documents aracı gerekir: {item['id']}")
            item["search_text"] = passages_text(item["passages"], texts)
        unknown = set(item["tools"]) - set(patterns_eval.TOOLS)
        if unknown:
            raise ValueError(f"araç bilinmiyor: {item['id']} ({', '.join(sorted(unknown))})")
    spec["entries"] = spec[key]
    return spec


def passages_text(refs: list[str], texts: dict[str, list[tuple[str, str]]]) -> str:
    """`dosya.md#başlık öneki` başvuruları → sahte `search_documents` yanıtı (kaynak numaralı). Eşleştirme
    `run_retrieval.passage` (tek bölüm eşleşmeli, yoksa ValueError)."""
    hits = [run_retrieval.passage(ref, texts) for ref in refs]
    return "\n".join(f"[{n}] {h.filename} › {' › '.join(h.heading_path)}: {h.content}" for n, h in enumerate(hits, 1))


def load_labels(spec: dict, path: Path = LABELS) -> dict:
    labels = yaml.safe_load(path.read_text(encoding="utf-8"))
    ps.validate_labels(labels, {t["id"]: len(t["goals"]) for t in spec["entries"]})
    return labels


def judge_template(path: Path = JUDGE_FILE) -> tuple[str, str]:
    """Yargıç istemi ve sürümü (`eval_common.judge_template`; başlık yorumu modele gitmez)."""
    return eval_common.judge_template(path)


def matrix(spec: dict, modes: list[PlanMode], profile: str, n: int = 0) -> list[dict]:
    """Deney öğeleri: öğe × mod (öğe başına modlar art arda). Kimlik sabit: `<profil>/<mod>/<öğe>`."""
    return [{"id": f"{profile}/{mode}/{e['id']}", "input": {"q": e["q"], "mode": str(mode)},
             "expected_output": e.get("check"),
             "metadata": {"label": e.get("family") or e.get("needs"), "mode": str(mode)},
             "entry": e, "mode": mode}
            for e in spec["entries"][: n or None] for mode in modes]


# --- sahte araçlar ---

CALCULATOR = SimpleEvalCalculator()


def calculate(expression: str) -> str:
    """Ürünün hesap aracıyla aynı (simpleeval adaptörü, aynı sınırlar ve sonuç biçimi). Hata araç hatası metni olur:
    `CalculationError` bir ValueError'dır (domain sınıfı evals'ten alınmaz, ANAYASA §4 / test_architecture)."""
    try:
        return CALCULATOR.calculate(expression)
    except ValueError as exc:
        return f"[hata] {exc}"


def responder(entry: dict):
    async def respond(name: str, args: dict) -> str:
        if name == "calculate":
            return calculate(str(args.get("expression", "")))
        if name == "search_documents" and entry.get("search_text"):
            return entry["search_text"]
        return patterns_eval.respond(entry, name, args)
    return respond


def content(entry: dict) -> str:
    q = entry["q"].strip()
    if entry.get("attachment"):
        a = entry["attachment"]
        return f"Kullanıcının eklediği dosya:\n\n### {a['name']}\n{a['text']}\n\n{q}"
    return q


def instructions(spec: dict, entry: dict) -> str:
    return spec["assistant"] + (f"\n\n{entry['instructions'].strip()}" if entry.get("instructions") else "")


# --- koşu ---

class Runner:
    def __init__(self, spec: dict, set_name: str, base_url: str, key: str, model: str, judge: str, context: int,
                 template: str, *, judge_gate: bool, thinking: reasoning_dim.Thinking = reasoning_dim.PLAIN,
                 calls: int | None = None) -> None:
        self.spec, self.set_name, self.base_url, self.key, self.model = spec, set_name, base_url, key, model
        self.judge, self.context, self.template, self.judge_gate, self.thinking = (judge, context, template,
                                                                                    judge_gate, thinking)
        self.limits = tool_calls.limits(patterns_eval.LIMITS, calls)

    async def task(self, item: dict) -> dict:
        entry, mode, seen = item["entry"], item["mode"], reasoning_dim.Observer()     # kanıt: giden seviye, bitiş
        async with httpx.AsyncClient(base_url=self.base_url, timeout=600, event_hooks=seen.hooks()) as http:
            try:
                with plan_log.capture() as decided:
                    out = await (self._multi if self.set_name == "multi" else self._triage)(http, entry, mode)
                out["plan_log"] = decided.row()
            except httpx.HTTPError as exc:     # geçit dışı ağ hatası (geçit hataları AppError: engine_bench `error`)
                out = {**FAILED, "error": type(exc).__name__}
        return {**out, **seen.row()}

    async def _multi(self, http: httpx.AsyncClient, entry: dict, mode: PlanMode) -> dict:
        out = await engine_bench.run_scenario(
            http, self.key, self.model, self.context, self.limits,
            [patterns_eval.TOOLS[n] for n in entry["tools"]], instructions(self.spec, entry), content(entry),
            responder(entry), orchestrator=self.spec["orchestrator"], plan=mode, thinking=self.thinking)
        row = ps.score_task(entry, out["calls"], out["answer"], out["steps"])
        goals, error = None, out["error"]
        if not error and out["answer"].strip():
            try:
                goals = await self._judge(http, entry, out["answer"])
            except (httpx.HTTPError, ValueError, KeyError) as exc:     # yargıç düştü: satırda görünür
                error = f"judge:{type(exc).__name__}"
        result = ps.judged_result(row, goals) if self.judge_gate else ps.rule_result(row)
        return {**row, "goals": goals, "result": result, "error": error, "answer": out["answer"],
                "seconds": out["seconds"], "tokens": out["tokens"], "subtasks": out["subtasks"]}

    async def _judge(self, http: httpx.AsyncClient, entry: dict, answer: str) -> list[bool] | None:
        """Okunamazsa bir kez yeniden; yine okunamazsa None (ölçülemedi)."""
        prompt = ps.judge_prompt(self.template, entry["q"], answer, entry["goals"])
        for _ in range(2):
            r = await http.post("/v1/chat/completions", headers={"Authorization": f"Bearer {self.key}"}, json={
                "model": self.judge, "temperature": 0, "max_tokens": 400,
                "messages": [{"role": "user", "content": prompt}]})
            r.raise_for_status()
            goals = ps.parse_goals(r.json()["choices"][0]["message"].get("content") or "", len(entry["goals"]))
            if goals is not None:
                return goals
        return None

    async def _triage(self, http: httpx.AsyncClient, entry: dict, mode: PlanMode) -> dict:
        definition = engine_bench.task_definition(instructions(self.spec, entry),
                                                  orchestrator=self.spec["orchestrator"], plan=mode)
        turns = [content(entry), *([entry["reply"]] if entry.get("reply") else [])]
        out = await engine_bench.run_chat(http, self.key, self.model, self.context, self.limits,
                                          [patterns_eval.TOOLS[n] for n in entry["tools"]],
                                          instructions(self.spec, entry), turns, responder(entry),
                                          definition=definition, thinking=self.thinking)
        row = ps.score_triage(entry, out)
        return {**row, "result": row["ok"], "error": out["error"], "answer": out["answer"], "answers": out["answers"]}


def row_of(res: experiments.Result, rep: int, run: str) -> dict:
    e, out = res.item["entry"], res.output
    return {**out, "id": e["id"], "key": res.item["id"], "mode": str(res.item["mode"]), "rep": rep,
            "family": e.get("family"), "needs": e.get("needs"), "findable": bool(e.get("findable")),
            "upgrade": bool(e.get("upgrade")), "answer_id": answer_id(run, res.item["id"], rep),
            "answer": (out.get("answer") or "")[:ANSWER_PREVIEW], "full_answer": out.get("answer") or "",
            "skipped": out.get("skipped") or [], "notes": out.get("notes") or []}


def _evaluate(item: dict, out: dict) -> list[dict]:
    return [{"name": "ok", "value": int(out.get("result") is True)},
            {"name": "plan", "value": int(bool(out.get("plan")))}]


def outcomes(rows: list[dict]) -> dict[str, dict]:
    """Gerileme tabanı: öğe → tekrar sırasıyla geçti / kaldı / ölçülemedi (None); `web: False` (n2)."""
    items: dict[str, dict] = {}
    for r in sorted(rows, key=lambda r: r["rep"]):
        items.setdefault(r["key"], {"web": False, "ok": []})["ok"].append(r["result"])
    return items


def compared_with(base: dict | None, current: dict, set_name: str, spec: dict) -> dict | None:
    """Tabana göre gerileme. Taban başka soru kuralıyla (ya da sürümsüz) yazıldıysa `clarify` öğeleri kıyasa girmez."""
    if base is None:
        return None
    dropped: list[str] = []
    if set_name == "triage" and base.get("rule") != ps.QUESTION_RULE:
        clarify = {e["id"] for e in spec["entries"] if e["needs"] == "clarify"}
        keys = {k for k in (*base["items"], *current["items"]) if k.rsplit("/", 1)[-1] in clarify}
        base, current, dropped = regression.without(base, current, keys)
    return {**regression.compare(base, current), "dropped": dropped}


def gates(set_name: str, spec: dict, rows: list[dict], compared: dict | None) -> list[Gate]:
    accept = spec["accept"]
    out = ps.multi_gates(accept, rows) if set_name == "multi" else ps.triage_gates(accept, rows)
    _, ok, value = regression.verdict(compared, accept["regression_max"])
    if compared and compared.get("dropped"):
        ok = None if ok and not compared["compared"] else ok        # kıyaslanan öğe kalmadı: geçti sayılmaz
        value += (f"; tabanın soru kuralı farklı (kural sürüm {ps.QUESTION_RULE} değil): {len(compared['dropped'])} "
                  "`clarify` öğesi kıyas dışı")
    return [*out, Gate(f"off modunda tabana göre gerileme ≤ {accept['regression_max']} (asistan profili, aynı r)", ok,
                       value)]


def report(set_name: str, spec: dict, rows: list[dict], *, model: str, judge: str, repeats: int, profile: str,
           modes: list[PlanMode], urls: list[str], judge_version: str, calibration: dict | None,
           compared: dict | None, calls: int | None = None) -> str:
    seed = (calibration or {}).get("seed")
    lines = [f"# Plan ölçümü — {set_name} ({datetime.now(UTC).date().isoformat()})", "",
             f"Model `strong` = {model}; yargıç `judge` = {judge} (istem sürümü {judge_version}); profil {profile}; "
             f"modlar {', '.join(map(str, modes))}; r={repeats}; satır {len(rows)}.", *tool_calls.lines(calls),
             f"Kalibrasyon: {_calibration_line(calibration)}; bölme tohumu {seed}. Puan birleştirme: {RULES}.",
             f"Langfuse: {', '.join(urls) if urls else 'yerel'}.", "", "## Kapı (önerilen varsayılan)", "",
             "| Ölçüt | Sonuç | Değer |", "|---|---|---|"]
    for gate in gates(set_name, spec, rows, compared):
        lines.append(f"| {gate.label} | {status(gate)} | {gate.value} |")
    lines += ["", "## Mod başına", "", "| Mod | Geçen / ölçülen (çoğunluk) | Plan açılan koşu |", "|---|---|---|"]
    for mode in modes:
        found = ps.decisions(rows, str(mode))
        measured = [v for v in found.values() if v is not None]
        own = [r for r in rows if r["mode"] == str(mode)]
        planned = sum(bool(r.get("plan")) for r in own)
        lines.append(f"| {mode} | {sum(measured)}/{len(measured)} | {planned}/{len(own)} |")
    lines += plan_log.lines(rows, ("mode", "family" if set_name == "multi" else "needs"), "result", "clarify_step")
    lines += [*ps.rule_lines(rows), "", STORED_NOTE] if set_name == "triage" else []
    failed = [r for r in rows if r["result"] is not True]
    lines += ["", "## Geçmeyen koşular", ""]
    lines += [f"- {r['key']} r{r['rep']}: {'ölçülemedi' if r['result'] is None else 'kaldı'}"
              f"{' — ' + '; '.join(r['notes']) if r['notes'] else ''}"
              f"{' — hata ' + r['error'] if r.get('error') else ''}" for r in failed] or ["- yok"]
    lines += regression.lines(compared)
    return "\n".join(lines) + "\n"


def _calibration_line(c: dict | None) -> str:
    """Kalibrasyon satırı (bağımsız ai-quality koşulu 4): seçim yöntemi, kappa, gözlenen uyum, sınıf oranı,
    okunamayan yargı."""
    if not c or c.get("answers", 0) == 0:
        return "etiket yok; yargıç bilgi satırı, başarı kurallı puan"

    def num(value: float | None) -> str:
        return "—" if value is None else f"{value:.2f}"
    return (f"{SAMPLE_RULE}; sınama {c['answers']} cevap, insanlar arası κ {num(c['inter'])} (gözlenen uyum "
            f"{num(c['inter_observed'])}), yargıç–insan κ {num(c['judge'])} (gözlenen uyum "
            f"{num(c['judge_observed'])}), \"karşılandı\" oranı {num(c['met_share'])}, okunamayan yargı "
            f"{c['unread']} → {'yargıç kapıda' if c['gate'] else 'yargıç bilgi satırı, başarı kurallı puan'}")


def calibrate(spec: dict, labels: dict) -> dict | None:
    """Etiketlenmiş koşunun yargıç kararlarıyla kalibrasyon (sınama etiketleri). Etiket yoksa None."""
    if not labels.get("labels") or not labels.get("run"):
        return None
    judged = json.loads((EVALS / labels["run"]).read_text(encoding="utf-8"))      # `-judge.json`: kimlik → karar
    return {**ps.calibration(labels, judged, spec["accept"]["kappa_min"]), "seed": labels["seed"]}


def dry_run(set_name: str, spec: dict, modes: list[PlanMode], profiles: list[str], repeats: int, n: int) -> None:
    entries = spec["entries"][: n or None]
    label = Counter(e.get("family") or e.get("needs") for e in entries)
    extra = Counter(k for e in entries for k in ("findable", "upgrade") if e.get(k))
    turns = sum(2 if e.get("reply") else 1 for e in entries)
    print(f"Set {set_name}: {len(entries)} öğe ({', '.join(f'{k} {v}' for k, v in sorted(label.items()))}"
          f"{''.join(f', {k} {v}' for k, v in sorted(extra.items()))}); orchestrator {spec['orchestrator']}.")
    for profile in profiles:
        if profile in PENDING:
            print(f"Profil {profile}: {PENDING[profile]} — koşmaz.")
            continue
        runs = len(entries) * len(modes) * repeats
        judge = runs if set_name == "multi" else 0
        print(f"Matris: {set_name} × {{{', '.join(map(str, modes))}}} × {profile} × r={repeats} = {runs} koşu "
              f"({turns * len(modes) * repeats} tur, ~{judge} yargıç çağrısı; motor çağrısı koşu başına çok turlu).")
    print(f"Plan sinyali (uyum katmanı): plan adımı `{ps.PLAN_TOOL}`, netleştirme adımı `{ps.CLARIFY_STEP}`; tanım "
          f"`plan_mode` ∈ {{{', '.join(m.value for m in PlanMode)}}}.")
    print("Kabul (önerilen varsayılan): " + ", ".join(f"{k}={v}" for k, v in spec["accept"].items()
                                                      if k not in ("baseline",)))
    if set_name == "multi":
        labels = yaml.safe_load(LABELS.read_text(encoding="utf-8"))
        print(f"Kalibrasyon etiketi: {len(labels.get('labels') or [])} satır (tohum {labels['seed']}, ayar payı "
              f"{labels['tune_share']}); yargıç istemi sürüm {judge_template()[1]}.")


def _parse(argv: list[str] | None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="Plan ölçümü (OS adım 1)")
    ap.add_argument("--set", choices=tuple(SETS), required=True, help="multi: çok adımlı iş; triage: basit iş")
    ap.add_argument("--plan", default="",
                    help="plan modları, virgülle (off | when_needed | always); kapı when_needed − off. Varsayılan "
                         "multi: üçü (always − off bilgi), triage: off,when_needed (n3)")
    ap.add_argument("--profile", choices=PROFILES, default="assistant",
                    help="assistant: setteki talimat; general: genel asistan (bağlama bekliyor)")
    ap.add_argument("-r", type=int, default=3, help="tekrar sayısı (kapı r=3)")
    ap.add_argument("-n", type=int, default=0, help="yalnızca ilk n öğe (hızlı deneme)")
    ap.add_argument("--baseline", type=Path, default=None, help=BASELINE_HELP)
    ap.add_argument("--reasoning", default="", help=reasoning_dim.HELP)
    tool_calls.add_argument(ap)
    ap.add_argument("--dry-run", action="store_true", help="seti yükle ve doğrula, koşu matrisini bas; ağ yok")
    return ap.parse_args(argv)


def _write_answers(set_name: str, out_file: Path, rows: list[dict]) -> None:
    """Set 1: kalibrasyon etiketlemesi için iki dosya (mod yok, yargıç ayrı). Set 2: kalan işi okumak için tek dosya."""
    if set_name == "multi":
        answers, verdicts = calibration_files(rows)
        files = (("-answers.json", answers), ("-judge.json", verdicts))
    else:
        files = (("-answers.json", triage_answers(rows)),)
    for suffix, body in files:
        out_file.with_name(out_file.stem + suffix).write_text(json.dumps(body, ensure_ascii=False, indent=1),
                                                              encoding="utf-8")


def triage_answers(rows: list[dict]) -> list[dict]:
    """Set 2'nin saklanan cevapları: koşu sırasıyla; ağ hatasıyla düşen koşu da yazılır (cevapsız). Set sentetik.
    Sayıların anlamı `STORED_NOTE`."""
    return [{"answer_id": r["answer_id"], "task": r["id"], "needs": r["needs"], "mode": r["mode"], "rep": r["rep"],
             "ok": r["result"], "missing": r["notes"], "answers": r.get("answers") or [], "error": r.get("error"),
             "plan_log": r.get("plan_log"), "seconds": r["longest_seconds"], "tokens": r["tokens"],
             "steps": r["step_count"]} for r in rows]


async def main(argv: list[str] | None = None, found: list[dict] | None = None) -> int:
    args = _parse(argv)
    try:
        modes = [PlanMode(m.strip()) for m in (args.plan or DEFAULT_MODES[args.set]).split(",") if m.strip()]
        levels = reasoning_dim.levels(args.reasoning)
    except ValueError:
        print(f"bilinmeyen plan modu ya da düşünme seviyesi: {args.plan} / {args.reasoning}", file=sys.stderr)
        return 2
    spec = load_set(args.set)
    labels = load_labels(spec) if args.set == "multi" else {}
    base, calls = (regression.load(args.baseline) if args.baseline else None,
                   tool_calls.effective(patterns_eval.LIMITS, args.tool_calls))
    if args.dry_run:
        dry_run(args.set, spec, modes, [args.profile, *(p for p in PENDING if p != args.profile)], args.r, args.n)
        print("\n".join([reasoning_dim.plan_line(levels), *tool_calls.lines(calls)]))
        return 0
    if len(levels) > 1:
        rc, table = await reasoning_dim.sweep(main, argv, levels, patterns_eval.REPORTS,
                                              f"planning-{args.set}{tool_calls.suffix(args.tool_calls)}", "Plan")
        print(table)
        return rc
    if args.profile in PENDING:
        print(f"profil {args.profile}: {PENDING[args.profile]}", file=sys.stderr)
        return 2
    calibration = calibrate(spec, labels) if labels else None
    template, version = judge_template()
    s = patterns_eval.EvalSettings()
    if not s.litellm_master_key:
        print("LITELLM_MASTER_KEY gerekli (infra/.env)", file=sys.stderr)
        return 2
    cat = catalog(s.models_file, s.model_backend)
    model, judge, context = cat.name("strong"), cat.name("judge"), cat.model("strong").context
    if isinstance(thinking := reasoning_dim.checked(levels[0], cat.model("strong").reasoning, model), str):
        print(thinking, file=sys.stderr)
        return 2
    items = matrix(spec, modes, args.profile, args.n)
    tail = reasoning_dim.suffix(args.reasoning) + tool_calls.suffix(args.tool_calls)
    _, _, dataset, description = SETS[args.set]
    stamp = experiments.run_name(f"planning-{args.set}{tail}")
    async with httpx.AsyncClient(base_url=s.litellm_base_url, timeout=600) as admin:
        r = await admin.post("/key/generate", headers={"Authorization": f"Bearer {s.litellm_master_key}"}, json={
            "key_alias": f"eval/planning-{uuid.uuid4().hex[:8]}", "duration": "12h",
            "models": sorted({model, judge}), "metadata": {"purpose": "eval"}})
        r.raise_for_status()
        key, token = r.json()["key"], r.json().get("token") or r.json()["key"]
        runner = Runner(spec, args.set, s.litellm_base_url, key, model, judge, context, template,
                        judge_gate=bool(calibration and calibration["gate"]), thinking=thinking,
                        calls=args.tool_calls)
        patterns_eval.REPORTS.mkdir(exist_ok=True)
        out_file = patterns_eval.REPORTS / f"{datetime.now(UTC).date().isoformat()}-planning-{args.set}{tail}.md"
        rows: list[dict] = []
        urls: list[str] = []
        started = time.perf_counter()
        try:
            for rep in range(1, args.r + 1):
                count = iter(range(1, len(items) + 1))

                def progress(res: experiments.Result, rep: int = rep, count=count) -> None:
                    o = res.output
                    print(f"[{rep}/{args.r} {next(count):3}/{len(items)}] {res.item['id']} "
                          f"{'GEÇTİ' if o.get('result') else 'KALDI'} plan={'var' if o.get('plan') else 'yok'} "
                          f"({o.get('seconds', 0):.0f} sn)", flush=True)

                with plan_log.listening():
                    done, url = await experiments.run(dataset, description, f"{stamp}-r{rep}", items, runner.task,
                                                      [_evaluate], progress)
                urls += [url] if url else []
                rows += [row_of(res, rep, stamp) for res in done]
                current = {"r": rep, regression.CALLS: calls, "items": outcomes(rows)}
                regression.write(out_file.with_suffix(".json"), rep, current["items"], calls=calls,
                                 rule=ps.QUESTION_RULE if args.set == "triage" else None)
                compared = compared_with(base, current, args.set, spec)
                out_file.write_text(report(args.set, spec, rows, model=model, judge=judge, repeats=rep,
                                           profile=args.profile, modes=modes, urls=urls, judge_version=version,
                                           calibration=calibration, compared=compared, calls=calls)
                                    + reasoning_dim.section(rows, thinking, "result", ("mode",), out_file), "utf-8")
                _write_answers(args.set, out_file, rows)       # iki set de sentetik
        finally:
            await admin.post("/key/delete", headers={"Authorization": f"Bearer {s.litellm_master_key}"},
                             json={"keys": [token]})
            if found is not None:       # düşünme seviyesi geçişi (`reasoning_dim.sweep`): karşılaştırma satırları
                found += reasoning_dim.stats(rows, thinking, "result", ("mode",), out_file)
    print(f"{out_file} ({time.perf_counter() - started:.0f} sn)")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
