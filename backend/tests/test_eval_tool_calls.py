"""Araç hakkı ölçümü (KDT3 adım 1): `--tool-calls` yalnız ölçüm sürecinde etkili, dosyalar hakka göre ayrılır, triage
eşiklerinin hepsi saklanan cevap dosyasından karma hesaplanabilir. Model ve ağ yok."""
import json
import re
import sys
from pathlib import Path

import pytest

from modules.studio.contract import PlanMode

EVALS = Path(__file__).resolve().parents[2] / "evals"
if str(EVALS) not in sys.path:
    sys.path.insert(0, str(EVALS))

import engine_bench  # noqa: E402
import plan_log  # noqa: E402
import planning_scoring as ps  # noqa: E402
import regression  # noqa: E402
import retrieval_store  # noqa: E402
import tool_calls  # noqa: E402
from patterns import run_eval as patterns_eval  # noqa: E402
from patterns import run_retrieval as retrieval  # noqa: E402
from planning import run_planning as planning  # noqa: E402

LIMITS = EVALS.parent / "infra" / "limits.toml"
TRIAGE = planning.load_set("triage")
FORCED = {"event": "agent.plan_forced", "always": False}
SEARCH, PLAN = {"tool": "mcp:bench/search_documents", "ok": True}, {"tool": "write_todos", "ok": True}
CLARIFY = {"tool": "clarify", "ok": True}


# --- sınır ---

def test_only_the_tool_call_limit_changes_and_no_file_is_written(tmp_path):
    before, stamp = LIMITS.read_bytes(), LIMITS.stat().st_mtime_ns
    product = engine_bench.Limits(LIMITS)._values
    other = product["agent_tool_calls_per_run"] + 7                       # ürün değeri ne olursa olsun farklı
    raised = engine_bench.Limits(tool_calls.limits(LIMITS, other))._values
    assert raised == {**product, "agent_tool_calls_per_run": other}
    assert tool_calls.limits(LIMITS, None) is LIMITS                       # bayraksız: ürünün dosyası, ek yok
    assert tool_calls.suffix(None) == ""
    assert tool_calls.effective(LIMITS, None) == other - 7 and tool_calls.effective(LIMITS, other) == other
    assert LIMITS.read_bytes() == before and LIMITS.stat().st_mtime_ns == stamp
    with pytest.raises(ValueError, match="sınır dosyada yok"):
        engine_bench.Limits(engine_bench.AdjustedLimits(LIMITS, {"adi_degisti": 30}))


@pytest.mark.parametrize("parse", [lambda a: planning._parse(["--set", "triage", *a]), retrieval._parse])
@pytest.mark.parametrize("value", ["0", "-1", "on"])
def test_the_flag_takes_one_or_more_in_both_runners(parse, value, capsys):
    assert parse([]).tool_calls is None and parse(["--tool-calls", "30"]).tool_calls == 30
    with pytest.raises(SystemExit):
        parse(["--tool-calls", value])
    capsys.readouterr()


# --- iki koşucu uçtan uca (sahte motor) ---

class _Admin:
    def __init__(self, *args, **kwargs):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return None

    async def post(self, url, **kwargs):
        request = planning.httpx.Request("POST", "http://x")
        return planning.httpx.Response(200, json={"key": "k", "token": "t"}, request=request)


@pytest.fixture
def bench(monkeypatch, tmp_path):
    """İki koşucunun ortak sahtesi; motora verilen sınırları ve Langfuse koşu adlarını toplar."""
    seen: dict[str, list] = {"calls": [], "names": []}

    async def local(dataset, description, name, items, task, evaluators, progress):
        seen["names"].append(name)
        done = []
        for item in items:
            out = await task(item)
            done.append(planning.experiments.Result(item, out, {e["name"]: e["value"] for ev in evaluators
                                                                for e in ev(item, out)}))
        return done, None

    async def chat(http, key, model, context, limits, *args, **kwargs):
        seen["calls"].append(engine_bench.Limits(limits)._values)
        if kwargs.get("fail"):
            raise RuntimeError
        return {"answers": ["SRV-07"], "answer": "SRV-07", "error": None, "calls": [("jira_search", {})],
                "turns": [{"steps": [], "step_count": 0, "seconds": 1.0, "tokens": 1}]}

    async def search(http, key, model, context, limits, *args, **kwargs):
        seen["calls"].append(engine_bench.Limits(limits)._values)
        return {**retrieval.EMPTY_OUT, "answer": "Merhaba.", "error": None}
    settings = type("S", (), {"litellm_master_key": "k", "litellm_base_url": "http://x", "model_backend": "ollama",
                              "models_file": EVALS.parent / "infra" / "models.toml"})
    monkeypatch.setattr(planning, "load_set", lambda name: {**TRIAGE, "entries": TRIAGE["entries"][:1]})
    monkeypatch.setattr(patterns_eval, "EvalSettings", settings)
    monkeypatch.setattr(patterns_eval, "REPORTS", tmp_path)
    monkeypatch.setattr(engine_bench, "run_chat", chat)
    monkeypatch.setattr(engine_bench, "run_retrieval", search)
    monkeypatch.setattr(planning.experiments, "run", local)
    monkeypatch.setattr(planning.httpx, "AsyncClient", _Admin)
    return seen


RUNS = {"triage": (planning.main, ["--set", "triage", "--plan", "off", "-r", "1"], "planning-triage"),
        "retrieval": (retrieval.main, ["-r", "1", "-n", "1", "--mode", "auto", "--instructions", "general"],
                      "patterns-retrieval")}


@pytest.mark.parametrize("name", RUNS)
async def test_both_values_leave_separate_files_that_carry_the_value(bench, tmp_path, capsys, name):
    main, argv, stem = RUNS[name]
    before = LIMITS.read_bytes()
    for flag in ([], ["--tool-calls", "15"], ["--tool-calls", "30"]):
        assert await main([*argv, *flag]) == 0
    product = engine_bench.Limits(LIMITS)._values
    assert bench["calls"] == [product, {**product, "agent_tool_calls_per_run": 15},
                              {**product, "agent_tool_calls_per_run": 30}]
    assert LIMITS.read_bytes() == before
    tails = sorted(re.sub(r"^\d{4}-\d\d-\d\d-", "", f.name) for f in tmp_path.iterdir())
    assert tails == sorted(f"{stem}{c}{t}" for c in ("", "-calls15", "-calls30")
                           for t in (".md", ".json", "-answers.json"))
    (raised,), (plain,) = tmp_path.glob("*-calls30.json"), tmp_path.glob(f"*-{stem}.json")
    default = product["agent_tool_calls_per_run"]
    assert regression.load(raised)["tool_calls"] == 30 and regression.load(plain)["tool_calls"] == default
    assert "`agent_tool_calls_per_run`): 30" in raised.with_suffix(".md").read_text(encoding="utf-8")
    assert f"`agent_tool_calls_per_run`): {default};" in plain.with_suffix(".md").read_text(encoding="utf-8")
    assert [("-calls30" in n, "-calls15" in n) for n in bench["names"]] == [(False, False), (False, True), (True, False)]
    if name == "retrieval":
        assert retrieval_store.load(next(tmp_path.glob("*-calls30-answers.json")))["tool_calls"] == 30
        assert retrieval_store.load(next(tmp_path.glob(f"*-{stem}-answers.json")))["tool_calls"] == default


async def test_the_suffix_follows_the_reasoning_level_and_a_sweep_keeps_its_own_table(bench, tmp_path, monkeypatch):
    spec = planning.reasoning_dim.ReasoningSpec(tuple(map(planning.reasoning_dim.ReasoningEffort, ("none", "low"))),
                                                "none", "low")
    monkeypatch.setattr(planning.reasoning_dim, "checked", lambda level, *_: planning.reasoning_dim.Thinking(level, spec))
    assert await planning.main([*RUNS["triage"][1], "--reasoning", "none,low", "--tool-calls", "30"]) == 0
    names = {re.sub(r"^\d{4}-\d\d-\d\d-", "", f.name) for f in tmp_path.glob("*.md")}
    assert names == {"planning-triage-reasoning-none-calls30.md", "planning-triage-reasoning-low-calls30.md",
                     "planning-triage-calls30-reasoning.md"}


@pytest.mark.parametrize("name", RUNS)
async def test_dry_run_shows_the_value_and_touches_nothing(monkeypatch, tmp_path, capsys, name):
    monkeypatch.setattr(patterns_eval, "REPORTS", tmp_path)
    main, argv = RUNS[name][0], ["--set", "triage"] if name == "triage" else ["--mode", "auto"]
    default = engine_bench.Limits(LIMITS).value("agent_tool_calls_per_run")
    assert await main([*argv, "--dry-run"]) == 0
    assert f"`agent_tool_calls_per_run`): {default};" in capsys.readouterr().out
    assert await main([*argv, "--dry-run", "--tool-calls", "30"]) == 0
    assert "`agent_tool_calls_per_run`): 30" in capsys.readouterr().out and not list(tmp_path.iterdir())


# --- saklanan sayılar ---

def _turn(steps, count=None, seconds=1.0, tokens=10, error=None):
    return {"steps": list(steps), "step_count": len(steps) if count is None else count, "seconds": seconds,
            "tokens": tokens, "calls": 0, "error": error}


async def test_step_count_is_the_retrieval_step_list_with_plan_and_nested_steps(monkeypatch):
    """Denetmen notu 2: iki set "15 adım"ı aynı sayar (plan ve alt görev adımları, alt adımlar dahil)."""
    steps = [{"tool": "search_documents", "ok": True}, {"tool": "write_todos", "ok": True},
             {"tool": "sub_task:general", "ok": True, "steps": [{"tool": "search_documents"}, {"tool": "calculate"}]}]

    class Runner:
        async def handle(self, *args, **kwargs):
            return type("Reply", (), {"body": {"choices": [{"message": {"content": "Bitti."}}], "usage": {},
                                               "metadata": {"steps": steps}}})
    monkeypatch.setattr(engine_bench, "build_eval_runner", lambda *a, **k: Runner())
    chat = await engine_bench.run_chat(None, "k", "m", 100, LIMITS, [], "S", ["Ara"], None)

    async def resolved(bench):
        return {"plan_mode": "off"}
    monkeypatch.setattr(engine_bench, "resolved_definition", resolved)
    found = await engine_bench.run_retrieval(None, "k", "m", 100, LIMITS, "S", retrieval.RetrievalMode("auto"),
                                             [("Ara", [])])
    assert chat["turns"][0]["step_count"] == len(found["steps"]) == 5 and ps.work_steps(chat["turns"][0]["steps"]) == 2


def _row(ident, mode, rep, turns, answers, calls=(), events=(), error=None):
    entry = next(i for i in TRIAGE["entries"] if i["id"] == ident)
    out = {"answers": list(answers), "answer": answers[-1], "calls": list(calls), "turns": turns, "error": error}
    row = ps.score_triage(entry, out)
    item = {"id": f"assistant/{mode}/{ident}", "entry": entry, "mode": PlanMode(mode)}
    output = {**row, "result": row["ok"], "error": error, "answer": out["answer"], "answers": out["answers"],
              "plan_log": {**plan_log.facts(events), "earlier_clarify": False}}
    return planning.row_of(planning.experiments.Result(item, output, {}), rep, "t")


def test_stored_row_gains_three_numbers_and_the_limit_is_read_per_turn():
    """Hak ve süre tur başınadır: iki kısa tur toplanıp "hakka ulaştı" sayılmaz; jeton bütün turların toplamıdır."""
    row = _row("cl-kac-gun", "off", 1, [_turn([], 8, 2.0, 100), _turn([], 9, 7.5, 300)], ["Hangi izin?", "Üç gün."])
    (stored,) = planning.triage_answers([row])
    assert (stored["seconds"], stored["tokens"], stored["steps"]) == (7.5, 400, 9) and row["seconds"] == 2.0
    assert set(stored) == {"answer_id", "task", "needs", "mode", "rep", "ok", "missing", "answers", "error", "plan_log",
                           "seconds", "tokens", "steps"}
    text = " ".join(planning.STORED_NOTE.split())
    assert "`seconds` en uzun turun süresi" in text and "`tokens` bütün turların toplamıdır" in text
    failed = {**planning.FAILED, "error": "ConnectError"}
    item = {"id": "assistant/off/np-selam", "entry": TRIAGE["entries"][0], "mode": PlanMode.OFF}
    (lost,) = planning.triage_answers([planning.row_of(planning.experiments.Result(item, failed, {}), 1, "t")])
    assert (lost["seconds"], lost["tokens"], lost["steps"], lost["error"]) == (0.0, 0, 0, "ConnectError")


# --- triage eşikleri saklanan dosyadan (denetmen notu 1) ---

def restored(stored):
    """Saklanan satır + set → eşik hesabının satırı. Plan açıldı mı `plan_log`'dan: yükseltme ya da seçim var; soru,
    `ready` ve çıkmayan taslak değil. İlk turda soru: `clarify`'da `missing`, öteki öğelerde cevap ve soru adımı."""
    entry = next(i for i in TRIAGE["entries"] if i["id"] == stored["task"])
    log, first = stored["plan_log"] or plan_log.facts([]), (stored["answers"] or [""])[0]
    marked = ps.asked(first, (entry.get("check") or {}).get("ask_phrases", [])) or log["clarify"]
    clarify = stored["needs"] == "clarify"
    counted = [int(n) for m in stored["missing"] for n in re.findall(r"^ilk turda (\d+) soru \(", m)]
    asked = "ilk turda soru yok" not in stored["missing"] and stored["error"] is None if clarify else marked
    plan = (log["forced"] or log["chosen"] or log["always"]) and not (log["clarify"] or log["ready"] or log["undrafted"])
    return {**stored, "id": stored["task"], "rule_ok": stored["ok"], "plan": plan, "upgraded": plan and log["forced"],
            "asked": asked, "by_verb": asked and not marked, "questions": max(counted, default=0),
            "needless_question": not clarify and marked and not stored["ok"], "clarify_step": log["clarify"],
            "findable": bool(entry.get("findable")), "upgrade": bool(entry.get("upgrade"))}


OPENED = (FORCED, {"event": "agent.plan", "phase": "draft", "steps": 2, "status": "running"})
UNCHOSEN = ({"event": "agent.plan", "phase": "draft", "steps": 0, "status": "failed", "reason": "no_tool_call"},)
BROKEN = (FORCED, {"event": "agent.plan", "phase": "draft", "steps": 0, "status": "failed", "reason": "no_tool_call"})
READY = (FORCED, {"event": "agent.plan", "phase": "ready", "supported": 2})
ASKED = (FORCED, {"event": "agent.plan", "phase": "clarify", "count": 1})


def _arm(slow=1.0, *, broken=False):
    """Bir hak değerinin satırları: her eşiğin iki tarafı da bulunsun diye karışık sonuçlar."""
    work, plain = (SEARCH, PLAN, SEARCH), (SEARCH,)
    done = "Evlenen çalışana üç gün mazeret izni verilir."
    found = [("search_documents", {})]
    rows = []
    for rep, mode in ((1, "off"), (2, "off"), (1, "when_needed"), (2, "when_needed")):
        on = mode == "when_needed"
        first = on and rep == 1
        rows += [
            _row("np-yillik-iznim", mode, rep, [_turn(work if first else plain, None, 4.0 * (slow if on else 1))],
                 ["20 gün izniniz var. Başka?"] if rep == 1 else ["Kaç yıldır çalışıyorsunuz?"], found,
                 OPENED if first else ()),
            _row("np-selam", mode, rep, [_turn((), None, 2.0 * (slow if on else 1), error="x" if rep == 2 else None)],
                 ["Merhaba, nasıl yardımcı olayım?"], error="x" if rep == 2 else None),
            _row("np-ekip-duyuru", mode, rep, [_turn((CLARIFY,) if first else (), None, 3.0)],
                 ["1. Hangi gün\n2. Hangi saat"] if first else ["Salı 10.00 toplantımız var."], (),
                 ASKED if first else ()),
            _row("up-ariza-bak", mode, rep, [_turn(plain if broken or not on else work)], ["SRV-07"], (),
                 (BROKEN if broken else OPENED) if on else ()),
            _row("pl-bolge-payi", mode, rep, [_turn(plain)], ["Bitti."], (), READY if on else ()),
            _row("pl-teklif-fark", mode, rep, [_turn(plain)], ["Bitti."], (), UNCHOSEN if on else ()),
            _row("cl-kac-gun", mode, rep, [_turn(()), _turn(plain)],
                 ["Hangi izin? Kim? Ne zaman? Neden?" if first and broken else "Hangi izin olduğunu yazın." if first
                  else "Hangi izin türünü soruyorsunuz?", done], found),
            _row("cl-mail", mode, rep, [_turn(()), _turn(plain)], ["Hazırladım.", done])]
    return rows


def _gates(rows):
    return {g.label: (g.ok, g.value) for g in ps.triage_gates(TRIAGE["accept"], rows) if not g.info}


@pytest.mark.parametrize("rows", [_arm(), _arm(3.0, broken=True)], ids=["15", "30"])
def test_every_triage_threshold_is_computed_from_the_stored_file(rows):
    stored = json.loads(json.dumps(planning.triage_answers(rows), ensure_ascii=False))
    live = _gates(rows)
    assert _gates([restored(s) for s in stored]) == live and len(live) == 9
    assert all(value != "ölçülemedi" for _, value in live.values())


def test_mixed_thresholds_take_reached_items_from_one_side_in_both_modes():
    """Karma hesap: ulaşan öğenin iki kipi de 30'dan, kalanlar 15'ten; saklanan dosya canlı satırla aynı sonucu verir."""
    low, high, taken = _arm(), _arm(3.0, broken=True), {"up-ariza-bak", "np-yillik-iznim"}

    def mixed(a, b):
        return [r for r in a if r["id"] not in taken] + [r for r in b if r["id"] in taken]
    live = _gates(mixed(low, high))
    files = [[restored(s) for s in planning.triage_answers(rows)] for rows in (low, high)]
    assert _gates(mixed(*files)) == live and live != _gates(low) and live != _gates(high)
