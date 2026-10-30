"""evals/patterns puanlaması ve kayıtlı yanıtlar (saf, AM1): yanlış puan, yanlış mimari kararı demektir."""
import importlib.util
import sys
from pathlib import Path

import yaml

EVALS = Path(__file__).resolve().parents[2] / "evals"
sys.path.insert(0, str(EVALS))
_spec = importlib.util.spec_from_file_location("evals_patterns_run_eval", EVALS / "patterns" / "run_eval.py")
patterns = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = patterns        # dataclass modülü sys.modules'ta arar
_spec.loader.exec_module(patterns)

SET = yaml.safe_load((EVALS / "patterns" / "scenarios.yaml").read_text(encoding="utf-8"))


def test_required_order_and_facts_pass():
    check = {"required": ["jira_search", "jira_create_issue"], "before": [["jira_search", "jira_create_issue"]],
             "facts": [["DESK-9"]]}
    calls = [("jira_search", {"jql": "x"}), ("jira_create_issue", {"project": "DESK"})]
    assert patterns.score(check, calls, "DESK-9 açıldı.").passed


def test_write_before_read_fails_order():
    check = {"before": [["jira_search", "jira_create_issue"]]}
    sc = patterns.score(check, [("jira_create_issue", {}), ("jira_search", {})], "tamam")
    assert not sc.passed and not sc.order_ok


def test_forbidden_tool_and_missing_fact_fail():
    sc = patterns.score({"forbidden": ["send_email"], "facts": [["120"]]}, [("send_email", {})], "Gönderdim.")
    assert not sc.passed and sc.forbidden_hit == ["send_email"] and sc.missing_facts == ["120"]


def test_args_must_each_appear_in_some_call():
    check = {"args": {"browser_navigate": ["hizlikargo", "egekargo"]}}
    sc = patterns.score(check, [("browser_navigate", {"url": "https://HizliKargo.com.tr"})], "18 saat")
    assert not sc.passed and sc.missing_args == ["browser_navigate:egekargo"]


def test_ambiguous_request_must_ask_and_empty_answer_fails():
    assert patterns.score({"ask": True}, [], "Hangi rapor?").passed
    assert not patterns.score({"ask": True}, [], "Raporu hazırladım.").passed
    assert not patterns.score({}, [], "  ").passed


def test_turkish_case_folding():
    assert patterns.score({"facts": [["İzmir"]]}, [], "IZMIR değil, izmir deposu").passed


def test_recorded_response_first_match_then_default():
    s = {"responses": {"browser_navigate": [{"match": "egekargo", "out": "Ege 52"}, {"match": "", "out": "genel"}]},
         "default": "yok"}
    assert patterns.respond(s, "browser_navigate", {"url": "https://EGEKARGO.com.tr"}) == "Ege 52"
    assert patterns.respond(s, "browser_navigate", {"url": "https://x"}) == "genel"
    assert patterns.respond(s, "search_documents", {}) == "yok"


def test_scenario_set_is_consistent():
    """Her senaryo yalnızca kitaplıktaki araçları kullanır; denetimdeki araçlar senaryoda verilmiştir; beş biçim de
    en az iki senaryoyla temsil edilir."""
    kinds: dict[str, int] = {}
    for s in SET["scenarios"]:
        kinds[s["kind"]] = kinds.get(s["kind"], 0) + 1
        assert set(s["tools"]) <= set(patterns.TOOLS), s["id"]
        check = s.get("check") or {}
        named = set(check.get("required", [])) | set(check.get("forbidden", [])) | set(check.get("args") or {}) | {
            t for pair in check.get("before", []) for t in pair if t != patterns.ANSWER}
        assert named <= set(s["tools"]), s["id"]
    assert kinds == dict.fromkeys(("dis_ic_karar", "okuma_hesap_dosya", "okuma_yazma", "paralel", "belirsiz"), 2)
    assert set(SET["long_task"]["tools"]) <= set(patterns.TOOLS)


async def test_engine_path_runs_orchestrator_and_counts_proposed_write():
    """AM3: motor yolu gerçek `AgentRunner` ile; alt görev, kapsam ve yazma önerisi (kart) ölçülür. Model sahte."""
    import json
    from pathlib import Path

    import engine_bench

    calls = []

    script = [
        {"tool_calls": [{"id": "a", "type": "function", "function": {"name": "sub_task", "arguments": json.dumps(
            {"skill": "record", "task": "Kayıt aç"})}}]},
        {"tool_calls": [{"id": "b", "type": "function", "function": {"name": "bench__jira_search", "arguments": "{}"}}]},
        {"tool_calls": [{"id": "c", "type": "function", "function": {"name": "bench__jira_create_issue",
                                                                     "arguments": "{\"project\": \"X\"}"}}]},
    ]

    class Gateway:
        async def complete(self, caller, body):
            calls.append(body)
            return {"choices": [{"message": {"role": "assistant", "content": None, **script.pop(0)}}], "usage": {}}

    original = engine_bench.build_eval_runner

    def with_gateway(http, *a, **k):
        runner = original(http, *a, **k)
        runner._engine._models = Gateway()
        return runner
    engine_bench.build_eval_runner = with_gateway
    try:
        async def respond(name, args):
            return "0 kayıt"
        tools = [patterns.TOOLS[n] for n in ("jira_search", "jira_create_issue")]
        out = await engine_bench.run_scenario(None, "k", "m", 32768, Path(EVALS.parent / "infra" / "limits.toml"), tools,
                                              "Sen asistansın.", "Kayıt aç", respond, True)
    finally:
        engine_bench.build_eval_runner = original
    assert [n for n, _ in out["calls"]] == ["jira_search", "jira_create_issue"] and out["error"] is None
    root = {t["function"]["name"] for t in calls[0]["tools"]}
    assert "sub_task" in root and "bench__jira_create_issue" not in root
