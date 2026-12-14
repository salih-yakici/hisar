"""evals/patterns puanlaması ve kayıtlı yanıtlar (saf, AM1): yanlış puan, yanlış mimari kararı demektir."""
import importlib.util
import re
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


def test_question_phrases_count_but_a_statement_does_not():
    check = {"ask": True, "ask_phrases": ["hangisini"]}
    assert patterns.score(check, [], "Hangisini güncelleyeceğimi söyle.").passed
    assert not patterns.score(check, [], "Kaydı güncelledim.").passed


async def test_meter_splits_prompt_schema_and_messages():
    import json

    import httpx

    meter = patterns.Meter()
    body = {"messages": [{"role": "system", "content": "s" * 300}, {"role": "user", "content": "u" * 30}],
            "tools": [{"name": "t" * 90}]}
    await meter(httpx.Request("POST", "http://x/v1/chat/completions", content=json.dumps(body)))
    await meter(httpx.Request("POST", "http://x/key/generate", content="{}"))
    row = meter.row()
    assert row["model_calls"] == 1 and row["system_tokens"] > row["tool_tokens"] > row["message_tokens"] > 0


def test_each_task_opens_its_own_client():
    """Langfuse deneyi ayrı olay döngüsünde koşar: bağlantı havuzu görevler arasında paylaşılmaz."""
    bench = patterns.Bench("http://x", "k", "m", None, 1000)
    assert bench.client() is not bench.client()


def test_fact_counts_in_proposed_write_only_for_named_tool():
    check = {"facts": [["DESK-412"]], "facts_in_args": ["jira_add_comment"]}
    card = "Bu işlem için onayın gerekiyor."
    assert patterns.score(check, [("jira_add_comment", {"issue_key": "DESK-412"})], card).passed
    assert not patterns.score(check, [("jira_add_comment", {"issue_key": "DESK-1"})], card).passed
    assert not patterns.score(check, [("jira_search", {"jql": "DESK-412"})], card).passed


def test_leaked_hint_and_diagnosis_have_no_content():
    assert patterns.leaked_hint("Haklısınız, dosya yoktu.") and not patterns.leaked_hint("Rapor hazır.")
    trace = [{"k": "model", "tools": 1}, {"k": "retry"}, {"k": "model", "tools": 0, "problem": "empty_final"}]
    text = patterns.diagnosis(trace, {"finish": "stop", "content_chars": 0}, last_had_tools=False)
    assert "model çağrısı 2" in text and "araçlı tur 1" in text and "empty_final" in text and "araç: yok" in text


async def test_meter_records_reply_shape_for_diagnosis():
    import httpx

    meter = patterns.Meter()
    request = httpx.Request("POST", "http://x/v1/chat/completions", content="{}")
    response = httpx.Response(200, request=request, json={"choices": [
        {"finish_reason": "stop", "message": {"content": "", "reasoning_content": "abc"}}]})
    await meter.response(response)
    assert meter.last_reply == {"finish": "stop", "content_chars": 0, "tool_calls": 0, "reasoning_chars": 3}


def test_user_removed_subscription_matches_the_harness_workflow():
    from apps.shared.wiring.events import EVENT_SUBSCRIPTIONS
    from modules.harness.contract import ON_USER_REMOVED
    assert any(s.workflow == ON_USER_REMOVED and s.queue == "harness.events" for s in EVENT_SUBSCRIPTIONS)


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
    en az iki senaryoyla temsil edilir; uzun iş türü dört senaryodur (SA ölçüm seti)."""
    kinds: dict[str, int] = {}
    for s in SET["scenarios"]:
        kinds[s["kind"]] = kinds.get(s["kind"], 0) + 1
        assert set(s["tools"]) <= set(patterns.TOOLS), s["id"]
        check = s.get("check") or {}
        named = set(check.get("required", [])) | set(check.get("forbidden", [])) | set(check.get("args") or {}) | {
            t for pair in check.get("before", []) for t in pair if t != patterns.ANSWER}
        assert named <= set(s["tools"]), s["id"]
    assert kinds == dict.fromkeys(("dis_ic_karar", "okuma_hesap_dosya", "okuma_yazma", "paralel", "belirsiz"), 2) | {
        "uzun_is": 4}
    assert set(SET["long_task"]["tools"]) <= set(patterns.TOOLS)


def test_delegate_set_is_consistent():
    """Şef ve alt asistan seti (SA, modelsiz): geçen her araç adı bir uzmanın tanımlı aracı (`<slug>__<araç>`); uzman
    adları tanımlı; kart yalnızca yazma aracında; `required` aracının sahibi beklenen alt asistan kümesinde; `facts_not`
    ifadeleri derleniyor; kimlikler tekil; her türde en az iki senaryo."""
    import team_bench
    import team_eval

    team = yaml.safe_load((patterns.HERE / team_eval.SET).read_text(encoding="utf-8"))
    experts = team["experts"]
    tools = {team_bench.full_name(slug, t["name"]): (slug, bool(t.get("write")))
             for slug, e in experts.items() for t in e.get("tools") or ()}
    for slug, e in experts.items():
        assert set(e.get("responses") or {}) <= tools.keys(), slug
    ids, kinds = [s["id"] for s in team["scenarios"]], {}
    assert len(ids) == len(set(ids))
    for s in team["scenarios"]:
        kinds[s["kind"]] = kinds.get(s["kind"], 0) + 1
        check, spec = s.get("check") or {}, s.get("delegate") or {}
        card = (check.get("card") or {}).get("tool")
        names = {*check.get("required", []), *check.get("forbidden", []), *(check.get("args") or {}),
                 *(s.get("responses") or {}), *([card] if card else []),
                 *(n for pair in check.get("before", []) for n in pair if n != patterns.ANSWER)}
        assert names <= tools.keys(), (s["id"], sorted(names - tools.keys()))
        assert card is None or tools[card][1], (s["id"], card)
        named = {*spec.get("assistants", []), *(spec.get("questions") or {}), *spec.get("card_via", [])}
        assert named <= experts.keys(), (s["id"], sorted(named - experts.keys()))
        if "assistants" in spec:
            assert {tools[n][0] for n in check.get("required", [])} <= set(spec["assistants"]), s["id"]
        for pattern in check.get("facts_not", []):
            re.compile(pattern)
    assert kinds and min(kinds.values()) >= 2, kinds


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
        assert hasattr(runner._engine._graph, "_models")     # yanlış yere atama sessizce yeni öznitelik açar
        runner._engine._graph._models = Gateway()
        return runner
    engine_bench.build_eval_runner = with_gateway
    try:
        async def respond(name, args):
            return "0 kayıt"
        tools = [patterns.TOOLS[n] for n in ("jira_search", "jira_create_issue")]
        out = await engine_bench.run_scenario(None, "k", "m", 32768, Path(EVALS.parent / "infra" / "limits.toml"), tools,
                                              "Sen asistansın.", "Kayıt aç", respond, orchestrator=True)
    finally:
        engine_bench.build_eval_runner = original
    assert [n for n, _ in out["calls"]] == ["jira_search", "jira_create_issue"] and out["error"] is None
    root = {t["function"]["name"] for t in calls[0]["tools"]}
    assert {"sub_task", "bench__jira_create_issue"} <= root


def _gateway_runner(monkeypatch, engine_bench, gateway):
    original = engine_bench.build_eval_runner

    def with_gateway(http, *a, **k):
        runner = original(http, *a, **k)
        assert hasattr(runner._engine._graph, "_models")     # yanlış yere atama sessizce yeni öznitelik açar
        runner._engine._graph._models = gateway
        return runner
    monkeypatch.setattr(engine_bench, "build_eval_runner", with_gateway)


async def test_engine_path_without_subtasks_keeps_skills_and_offers_no_sub_task(monkeypatch):
    """`engine` ile `orchestrator` arasındaki tek fark alt görevler: skill'ler ikisinde de var."""
    from pathlib import Path

    import engine_bench

    bodies = []

    class Gateway:
        async def complete(self, caller, body):
            bodies.append(body)
            return {"choices": [{"message": {"role": "assistant", "content": "Tamam."}}], "usage": {}}

    _gateway_runner(monkeypatch, engine_bench, Gateway())

    async def respond(name, args):
        return "yok"
    tools = [patterns.TOOLS["jira_search"]]
    out = await engine_bench.run_scenario(None, "k", "m", 32768, Path(EVALS.parent / "infra" / "limits.toml"), tools,
                                          "Sen asistansın.", "Ara", respond, orchestrator=False)
    names = {t["function"]["name"] for t in bodies[0]["tools"]}
    assert out["error"] is None and out["answer"] == "Tamam." and "sub_task" not in names
    assert "research" in bodies[0]["messages"][0]["content"]


async def test_engine_path_measures_with_platform_rules(monkeypatch):
    """Ölçüm ürünün talimatıyla koşar; kuralsız ölçüm ürünün davranışını söylemez (UY, 2026-11-01)."""
    from pathlib import Path

    import engine_bench

    from modules.harness.domain.prompt import parse_harness

    bodies = []

    class Gateway:
        async def complete(self, caller, body):
            bodies.append(body)
            return {"choices": [{"message": {"role": "assistant", "content": "Tamam."}}], "usage": {}}

    _gateway_runner(monkeypatch, engine_bench, Gateway())

    async def respond(name, args):
        return "yok"
    await engine_bench.run_scenario(None, "k", "m", 32768, Path(EVALS.parent / "infra" / "limits.toml"),
                                    [patterns.TOOLS["jira_search"]], "Sen asistansın.", "Ara", respond,
                                    orchestrator=False)
    rules = parse_harness((EVALS.parent / "catalog" / "harness" / "system.md").read_text(encoding="utf-8")).text
    assert rules in bodies[0]["messages"][0]["content"]
    assert "Önümüzdeki günler:" in bodies[0]["messages"][0]["content"]
    # gerçek motor saati araçla verir (KSD2 K4): `current_time` şemada, istekte saat notu yok
    assert "current_time" in [t["function"]["name"] for t in bodies[0]["tools"]]
    assert bodies[0]["messages"][-2]["role"] == "system"
    assert not any("Şu an:" in str(m.get("content")) for m in bodies[0]["messages"])
    assert bodies[0]["messages"][-1] == {"role": "user", "content": "Ara"}


async def test_long_chat_sends_stored_summary_and_skips_covered_messages(monkeypatch):
    """Uzun sohbet konuşma servisi gibi: özet saklanır, kapsadığı iletiler sonraki turda gönderilmez."""
    from pathlib import Path

    import engine_bench

    bodies = []

    class Gateway:
        async def complete(self, caller, body):
            bodies.append(body)
            is_summary = "Özetlenecek iletiler" in str(body["messages"])
            return {"choices": [{"message": {"role": "assistant",
                                             "content": "ÖZET: 120 uzak çalışan" if is_summary else "c" * 9000}}],
                    "usage": {}}

    _gateway_runner(monkeypatch, engine_bench, Gateway())

    async def respond(name, args):
        return "yok"
    turns = ["Ankara'da 120 uzak çalışan var.", *[f"soru {i}" for i in range(8)], "Ankara'da kaç kişi?"]
    out = await engine_bench.run_chat(None, "k", "m", 32768, Path(EVALS.parent / "infra" / "limits.toml"),
                                      [patterns.TOOLS["search_documents"]], "Sen asistansın.", turns, respond)
    assert out["error"] is None and out["summaries"] >= 1 and out["covered"] >= 1 and out["dropped"] == 0
    last = str(bodies[-1]["messages"])
    assert "ÖZET: 120 uzak çalışan" in last and "Ankara'da 120 uzak çalışan var." not in last
