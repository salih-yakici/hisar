"""Düşünme seviyesi ölçüm boyutu (RE adım 7, `evals/reasoning_dim.py`): seviye koşucudan modele gerçekten gider (PY
setleri `run_planning`, GY profilleri `run_retrieval`), rapor gönderileni kanıt olarak yazar, desteklenmeyen seviye
koşuyu başlatmaz, seviyesiz geçiş bugünkü çağrıyla aynıdır. Model geçidi HTTP sınırında sahte; ölçüm yok."""
import importlib.util
import json
import sys
from pathlib import Path

import httpx
import pytest

from modules.inference.contract import ReasoningEffort, ReasoningSpec
from modules.studio.contract import PlanMode, RetrievalMode

EVALS = Path(__file__).resolve().parents[2] / "evals"
for folder in (EVALS, EVALS / "planning"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))
LIMITS = EVALS.parent / "infra" / "limits.toml"
HIGH, LOW, NONE = ReasoningEffort.HIGH, ReasoningEffort.LOW, ReasoningEffort.NONE
SPEC = ReasoningSpec((NONE, LOW, HIGH, ReasoningEffort.XHIGH), NONE, HIGH)
CLIENT = httpx.AsyncClient                    # gerçek sınıf (sahte alt sınıf her çağrıda bundan)


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module                # dataclass modülü sys.modules'ta arar
    spec.loader.exec_module(module)
    return module


rd = _load("evals_reasoning_dim_re", EVALS / "reasoning_dim.py")
planning = _load("evals_planning_run_planning_re", EVALS / "planning" / "run_planning.py")
retrieval = _load("evals_patterns_run_retrieval_re", EVALS / "patterns" / "run_retrieval.py")


def _fake_gateway(monkeypatch, bodies: list[dict], finish: str = "stop", completion: int = 5) -> None:
    """Koşucuların açtığı her istemci sahte LiteLLM'e gider (`httpx.AsyncClient` alt sınıfı, olay kancaları korunur)."""
    def reply(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/embeddings"):
            return httpx.Response(200, json={"data": [{"embedding": [0.0] * 8}]})
        bodies.append(json.loads(request.content))
        return httpx.Response(200, json={
            "choices": [{"finish_reason": finish, "message": {"role": "assistant", "content": "Merhaba, buyrun."}}],
            "usage": {"prompt_tokens": 3, "completion_tokens": completion, "total_tokens": 3 + completion,
                      "completion_tokens_details": {"reasoning_tokens": 4}}})

    class Fake(CLIENT):
        def __init__(self, **kwargs):
            super().__init__(transport=httpx.MockTransport(reply), **kwargs)
    monkeypatch.setattr(httpx, "AsyncClient", Fake)
    monkeypatch.setenv("EVAL_LANGFUSE", "0")          # deney yerelde (experiments.run)


def _answers(bodies: list[dict]) -> list[dict]:
    """Motorun cevap çağrıları (gövdede `metadata`, `max_tokens` yok)."""
    return [b for b in bodies if "metadata" in b and "max_tokens" not in b]


# --- seviye listesi ve katalog denetimi ---

def test_levels_parse_in_order_and_empty_means_no_dimension():
    assert rd.levels("") == [None]
    assert rd.levels("none, low,high") == [NONE, LOW, HIGH]
    assert rd.levels("unset,high") == [None, HIGH]
    for bad in ("huge", "high,high", "none,maximal"):
        with pytest.raises(ValueError, match="bilinmiyor ya da tekrar"):
            rd.levels(bad)


def test_unsupported_level_stops_the_run_instead_of_measuring_off():
    """Kırmızı örnek: listede olmayan seviye çağrıda temizlenir; ölçüm sessizce Kapalı'yı ölçerdi."""
    assert rd.resolve(HIGH, SPEC, "m") == rd.Thinking(HIGH, SPEC)
    assert rd.resolve(None, None, "m") == rd.PLAIN
    with pytest.raises(ValueError, match="desteklemiyor"):
        rd.resolve(ReasoningEffort.MAX, SPEC, "m")
    with pytest.raises(ValueError, match="düşünme yeteneği yok"):
        rd.resolve(HIGH, None, "m")
    assert "desteklemiyor" in rd.checked(ReasoningEffort.MAX, SPEC, "m")


def test_report_name_and_runner_kwargs_are_unchanged_without_the_flag():
    """Bayraksız geçiş bugünkü dosya adı ve bugünkü `build_eval_runner` çağrısı (taban eski çekirdekte de koşar)."""
    assert rd.suffix("") == "" and rd.suffix("high") == "-reasoning-high" and rd.suffix("unset") == "-reasoning-unset"
    assert rd.PLAIN.kwargs() == {} and rd.Thinking(HIGH, SPEC).kwargs() == {"reasoning": SPEC}
    assert rd.PLAIN.settings({"documents": True}) == {"documents": True}


async def test_bad_level_exits_two_in_both_runners():
    assert await planning.main(["--set", "triage", "--reasoning", "huge", "--dry-run"]) == 2
    assert await retrieval.main(["--reasoning", "huge", "--dry-run"]) == 2


# --- seviye koşucudan modele (kırmızı örnek: koşucuya geçmezse) ---

async def test_planning_runner_sends_the_level_and_records_it(monkeypatch):
    """PY seti (set 2 `run_chat`, set 1 `run_scenario`): cevap çağrısında `reasoning_effort`, satırda kanıt."""
    for set_name, spec in (("triage", planning.load_set("triage")), ("multi", planning.load_set("multi"))):
        bodies: list[dict] = []
        _fake_gateway(monkeypatch, bodies)
        item = planning.matrix(spec, [PlanMode.OFF], "assistant", n=1)[0]
        runner = planning.Runner(spec, set_name, "http://litellm", "k", "m", "j", 32768, "", judge_gate=False,
                                 thinking=rd.Thinking(HIGH, SPEC))
        row = await runner.task(item)
        answers = _answers(bodies)
        assert answers and all(b["reasoning_effort"] == "high" for b in answers), set_name
        assert row["sent"] == {"high": len(answers)} and row["reasoning_tokens"] == 4 * len(answers)
        assert row["finish"] == {"stop": len(answers)} and row["completion"] == [5] * len(answers)
        assert all("reasoning_effort" not in b for b in bodies if "metadata" not in b)       # yargıç düşünmesiz


async def test_planning_runner_without_a_level_sends_nothing(monkeypatch):
    bodies: list[dict] = []
    _fake_gateway(monkeypatch, bodies)
    spec = planning.load_set("triage")
    row = await planning.Runner(spec, "triage", "http://litellm", "k", "m", "j", 32768, "", judge_gate=False).task(
        planning.matrix(spec, [PlanMode.OFF], "assistant", n=1)[0])
    assert all("reasoning_effort" not in b for b in bodies) and set(row["sent"]) == {rd.NOT_SENT}


async def test_general_profiles_carry_the_level_and_the_base_shows_it_did_not(monkeypatch):
    """GY profilleri: portal genel sohbeti kurum ayarından seviyeyi gönderir; taban (değerlendirme kanalı, API genel
    asistanı) seviye taşımaz ve kanıt sütunu bunu `FARKLI` diye yazar (sessizce Kapalı ölçülmez)."""
    spec = retrieval.load_set()
    found = {}
    names: list[str] = []
    monkeypatch.setattr(retrieval.experiments, "run_name", lambda label: names.append(label) or label)
    for name in ("general", "general_base"):
        bodies: list[dict] = []
        _fake_gateway(monkeypatch, bodies)
        items = [it for it in retrieval.matrix(spec, [RetrievalMode.AUTO], [name]) if it["metadata"]["kind"] == "chat"]
        rows, _ = await retrieval._measure(spec, items[:1], 1, "http://litellm", "k", "m", "j", 32768,
                                           thinking=rd.Thinking(HIGH, SPEC), tail=rd.suffix("high"))
        found[name] = rd.stats(rows, rd.Thinking(HIGH, SPEC), "ok", retrieval.GROUP, Path("r.md"))[0]
        assert rows[0]["sent"] and rows[0]["seconds"] >= 0
    assert set(found["general"]["sent"]) == {"high"} and rd.evidence(found["general"]) == "aynı"
    assert set(found["general_base"]["sent"]) == {rd.NOT_SENT} and rd.evidence(found["general_base"]) == "FARKLI"
    assert names == ["retrieval-reasoning-high-1"] * 2           # Langfuse koşu adında seviye eki (bayraksız: aynı)


async def test_dry_run_shows_the_level_each_profile_sends():
    import engine_bench

    thinking = rd.dry(HIGH)
    portal = await engine_bench.model_tools(LIMITS, "", RetrievalMode.AUTO, web=False,
                                            profile=engine_bench.GeneralProfile(True), thinking=thinking)
    base = await engine_bench.model_tools(LIMITS, "", RetrievalMode.AUTO, web=False,
                                          profile=engine_bench.GeneralProfile(False), thinking=thinking)
    plain = await engine_bench.model_tools(LIMITS, "x", RetrievalMode.AUTO, web=False, thinking=thinking)
    unset = await engine_bench.model_tools(LIMITS, "x", RetrievalMode.AUTO, web=False)
    assert (portal["sent_reasoning"], base["sent_reasoning"], plain["sent_reasoning"]) == ("high", None, "high")
    assert unset["sent_reasoning"] is None


async def test_no_level_keeps_the_eval_runner_call_as_before(monkeypatch):
    """Seviyesiz geçişte `build_eval_runner`'a `reasoning` anahtarı hiç geçmez (eski çekirdeğin imzası)."""
    import engine_bench

    calls: list[dict] = []
    original = engine_bench.build_eval_runner

    def capture(*args, **kwargs):
        calls.append(kwargs)
        return original(*args, **kwargs)
    monkeypatch.setattr(engine_bench, "build_eval_runner", capture)
    async with httpx.AsyncClient(base_url="http://dry-run") as http:
        engine_bench._runner(http, "m", 32768, LIMITS, [], engine_bench.Client(None),
                             engine_bench.task_definition("S", orchestrator=False))
        engine_bench._runner(http, "m", 32768, LIMITS, [], engine_bench.Client(None),
                             engine_bench.task_definition("S", orchestrator=False), None, rd.Thinking(HIGH, SPEC))
        engine_bench.retrieval_bench(http, "k", "m", 32768, LIMITS, "x", RetrievalMode.AUTO, web=False)
    assert [("reasoning" in k) for k in calls] == [False, True, False]


# --- kanıt ve rapor ---

def _request(body: dict) -> httpx.Request:
    return httpx.Request("POST", "http://litellm/v1/chat/completions", json=body)


async def test_observer_counts_answer_and_side_calls_and_length_without_content():
    seen = rd.Observer()
    answer, side = {"metadata": {}, "reasoning_effort": "low"}, {"metadata": {}, "max_tokens": 3}
    for body in (answer, answer, side, {"model": "judge"}):
        await seen.request(_request(body))
    for body, finish in ((answer, "stop"), (answer, "length"), (side, "length")):
        await seen.response(httpx.Response(200, request=_request(body), json={
            "choices": [{"finish_reason": finish, "message": {"content": "gizli metin"}}],
            "usage": {"completion_tokens_details": {"reasoning_tokens": 10}}}))
    await seen.response(httpx.Response(200, request=_request({**answer, "stream": True}), content=b"data: x"))
    row = seen.row()
    assert row == {"sent": {"low": 2}, "aux_sent": {"yok": 1}, "finish": {"stop": 1, "length": 1, "okunmadı": 1},
                   "reasoning_tokens": 20, "completion": [0, 0]}
    assert set(row) == set(rd.FIELDS)
    assert "gizli" not in json.dumps(row)


def test_stats_rows_carry_sent_level_length_rate_and_latency_percentiles():
    rows = [{"mode": "off", "result": True, "seconds": float(s), "tokens": 100, "error": None,
             "sent": {"high": 2}, "aux_sent": {}, "finish": {"stop": 1, "length": 1} if s == 10 else {"stop": 2},
             "reasoning_tokens": 50} for s in range(1, 11)]
    rows.append({**rows[0], "result": None, "error": "turn1:model_timeout", "seconds": 99.0})
    s = rd.stats(rows, rd.Thinking(HIGH, SPEC), "result", ("mode",), Path("x-reasoning-high.md"))[0]
    assert (s["level"], s["group"], s["passed"], s["measured"], s["runs"]) == ("high", "off", 10, 10, 11)
    assert (s["p50"], s["p90"], s["p95"]) == (5.0, 9.0, 10.0)                  # hatalı koşunun süresi sayılmaz
    assert (s["length"], s["calls"], s["length_runs"]) == (1, 22, 1)
    line = rd.lines([s])[2]
    assert "| high | off | high ×22 | aynı | 10/10 | 5.0 sn | 9.0 sn | 10.0 sn |" in line and "1/22 (5%)" in line
    plain = rd.stats(rows, rd.PLAIN, "result", ("mode",), Path("x.md"))[0]
    assert rd.evidence(plain) == "FARKLI"                     # alan gönderilmesi beklenirken seviye gitmiş


async def test_sweep_runs_each_level_and_rewrites_the_comparison(tmp_path):
    seen: list[list[str]] = []

    async def main(argv, found):
        seen.append(argv)
        level = argv[-1]
        found.append({"level": level, "expected": level, "group": "off", "runs": 1, "passed": 1, "measured": 1,
                      "p50": 1.0, "p90": 1.0, "p95": 1.0, "tokens": 1, "reasoning": 0, "sent": {level: 1},
                      "aux_sent": {}, "calls": 1, "length": 0, "unread": 0, "length_runs": 0, "cap": 8000,
                      "cut": 0, "max_completion": 9, "cut_runs": 0, "report": f"p-{level}.md"})
        return 1 if level == "low" else 0
    code, table = await rd.sweep(main, ["--set", "multi", "--reasoning", "none,low"], [NONE, LOW], tmp_path,
                                 "planning-multi", "Plan")
    assert code == 1 and [a[-2:] for a in seen] == [["--reasoning", "none"], ["--reasoning", "low"]]
    (out,) = tmp_path.glob("*-planning-multi-reasoning.md")
    assert table == out                                       # yolu koşucu basar (print yalnız CLI'da)
    text = out.read_text(encoding="utf-8")
    assert "p-none.md, p-low.md" in text and "| low | off | low ×1 | aynı |" in text


# --- ürün cevap sınırı (ai-quality teslim kapısı §11 YÜKSEK) ---

def test_product_cap_is_read_from_limits_not_embedded():
    """Sınır `infra/limits.toml`'dan (koşucuların `LIMITS`'i); geçici dosyada değiştirilen sınır okunur."""
    assert rd.LIMITS == planning.patterns_eval.LIMITS == retrieval.patterns_eval.LIMITS


def test_product_cap_follows_the_limits_file(tmp_path):
    limits = tmp_path / "limits.toml"
    limits.write_text("[x]\nrequest_output_tokens = 120\n", encoding="utf-8")
    assert rd.output_cap(limits) == 120
    rows = [{"mode": "off", "result": True, "seconds": 1.0, "tokens": 1, "completion": [119, 120]}]
    s = rd.stats(rows, rd.PLAIN, "result", ("mode",), Path("x.md"), limits)[0]
    assert (s["cap"], s["cut"], s["cut_runs"], s["max_completion"]) == (120, 1, 1, 120)


async def test_answer_at_the_product_cap_is_counted_as_cut(monkeypatch):
    """Kırmızı örnek: ölçümde `max_tokens` yok, sunucu `stop` der; `completion_tokens` ürün sınırına ulaşan cevap
    "üründe kesilirdi" sayılmazsa ürün kesmesi raporda görünmezdi."""
    cap = rd.output_cap()
    bodies: list[dict] = []
    _fake_gateway(monkeypatch, bodies, completion=cap)
    spec = planning.load_set("triage")
    row = await planning.Runner(spec, "triage", "http://litellm", "k", "m", "j", 32768, "", judge_gate=False,
                                thinking=rd.Thinking(HIGH, SPEC)).task(
        planning.matrix(spec, [PlanMode.OFF], "assistant", n=1)[0])
    assert not any(b.get("max_tokens") == cap for b in bodies)            # ölçüme ürün sınırı eklenmedi
    s = rd.stats([row], rd.Thinking(HIGH, SPEC), "result", ("mode",), Path("x.md"))[0]
    assert s["length"] == 0 and s["cut"] == s["calls"] > 0 and s["cut_runs"] == 1 and s["max_completion"] == cap
    line = rd.section([row], rd.Thinking(HIGH, SPEC), "result", ("mode",), Path("x.md"))
    assert f"{s['cut']}/{s['calls']} / 1/1 (sınır {cap})" in line and "Üründe kesilirdi" in line
