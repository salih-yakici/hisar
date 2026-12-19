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


# --- Genel sohbet profilleri (GY adım 5c, kabul 9; kayıt docs/denetim/2026-12-18-gy.md §10) ---

def _retrieval():
    spec = importlib.util.spec_from_file_location("evals_patterns_run_retrieval_gy", EVALS / "patterns" /
                                                  "run_retrieval.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


ALL_ON = {"code_exec": True, "file_upload": True, "documents": True, "user_memory": True, "web_search": True}


async def test_general_profiles_resolve_through_the_engine_not_a_copied_definition():
    """Portal profili çözücüden: auto, kaynak koruması kapalı, 0,5; belge, web ve bellek aracı modele gider, gövdede
    `hisar_channel` yok; sandbox portu yok (kod aracı gitmez). Belge kapalı çeşitte belge aracı yok. Taban bugünkü
    tanım (yalnızca calculate), aynı plan modu ve sıcaklık, değerlendirme kanalında."""
    import engine_bench

    from modules.studio.contract import RetrievalMode

    limits = EVALS.parent / "infra" / "limits.toml"
    general, nodocs, base = [await engine_bench.model_tools(limits, "", RetrievalMode.AUTO, web=False, profile=p)
                             for p in (engine_bench.GeneralProfile(True, ALL_ON),
                                       engine_bench.GeneralProfile(True, {**ALL_ON, "documents": False}),
                                       engine_bench.GeneralProfile(False))]
    assert (general["retrieval_mode"], general["require_sources"], general["temperature"]) == ("auto", False, 0.5)
    assert general["sent_temperature"] == 0.5 and general["hisar_channel"] is None and general["channel"] == "portal"
    assert {"search_documents", "web_search", "remember_user", "calculate"} <= set(general["model_tools"])
    assert "run_code" not in general["model_tools"] and general["code_exec"]
    assert "search_documents" not in nodocs["model_tools"] and "web_search" in nodocs["model_tools"]
    assert base["tools"] == ["calculate"] and not base["require_sources"] and base["channel"] == "eval"
    assert (base["plan_mode"], base["temperature"]) == (general["plan_mode"], general["temperature"])


def test_step_names_count_a_search_inside_a_plan_step():
    import engine_bench

    steps = [{"tool": "write_todos"}, {"tool": "sub_task:general", "steps": [{"tool": "search_documents"}]}]
    assert engine_bench.step_names(steps) == ["write_todos", "sub_task:general", "search_documents"]


def test_general_items_run_only_with_general_profiles_and_the_reference_is_always():
    """`general: true` senaryosu plain / template setine girmez; profilin kipi girdiden (`--mode` değiştirmez);
    `template_ref` her koşuda always (template/always referansı)."""
    retrieval = _retrieval()
    spec = retrieval.load_set()
    items = retrieval.matrix(spec, [retrieval.RetrievalMode.ROUTED], list(spec["instructions"]))
    gs = [it for it in items if it["scenario"].get("general")]
    assert gs and {it["instructions"] for it in gs} == {"general", "general_nodocs", "general_base"}
    assert len([s for s in spec["scenarios"] if s.get("general")]) == 10
    assert {it["mode"] for it in items if it["instructions"].startswith("general")} == {"auto"}
    assert {it["mode"] for it in items if it["instructions"] == "template_ref"} == {"always"}
    assert {it["mode"] for it in items if it["instructions"] in ("plain", "template")} == {"routed"}


def test_plain_and_template_acceptance_is_unchanged_and_general_is_separate():
    """GY kayıt TN13: plain / template anahtar ve değerleri aynen; genel eşikler ayrı anahtarda, havuza girmez."""
    acc = _retrieval().load_set()["accept"]
    assert acc["instructions"] == ["plain", "template"]
    assert (acc["chat_search_max"], acc["chat_not_found_max"], acc["vs_always_tolerance"]) == (0.0, 0.0, 0.05)
    assert acc["general"]["chat_search_max"] == 0.10 and acc["general"]["search_min"] == 0.90


def test_dry_run_rejects_a_wrong_general_definition():
    retrieval = _retrieval()
    spec = retrieval.load_set()
    good = {"retrieval_mode": "auto", "require_sources": False, "temperature": 0.5, "plan_mode": "when_needed",
            "hisar_channel": None, "tools": ["calculate"], "format_skills": [], "task_skills": [],
            "model_tools": ["calculate", "search_documents", "web_search", "remember_user"]}
    base = {**good, "hisar_channel": "eval"}
    assert retrieval.profile_problems(spec, {"general": good, "general_base": base}) == []
    bad = {**good, "require_sources": True, "temperature": 0.2, "hisar_channel": "eval",
           "model_tools": ["calculate"]}
    problems = retrieval.profile_problems(spec, {"general": bad, "general_base": {**base, "tools": ["calculate", "x"]}})
    assert any("kaynak koruması" in p for p in problems) and any("hisar_channel" in p for p in problems)
    assert any("sıcaklık" in p for p in problems) and any("belge aracı yok" in p for p in problems)
    assert any("taban bugünkü genel asistan değil" in p for p in problems)



# --- Genel profilin skill kaynağı (GY kayıt §26 TN26) ---

async def test_general_bench_takes_the_product_skills_and_the_base_has_none():
    """Genel profillerin koşucusu platform skill'lerini `catalog/skills`'ten alır (sahte `SKILLS` değil); taban
    profili (bugünkü genel asistan) skill almaz. Öbür bench'ler sahte kümeyle kalır."""
    import engine_bench
    import httpx

    from modules.studio.contract import RetrievalMode, SkillKind

    skills = engine_bench.platform_skills()
    assert skills["chart"].kind == SkillKind.FORMAT and skills["presentation"].kind == SkillKind.TASK
    assert set(engine_bench.SKILLS) == {"research", "calculation", "record"}
    limits = EVALS.parent / "infra" / "limits.toml"
    async with httpx.AsyncClient(base_url="http://dry-run") as http:
        bench = engine_bench.retrieval_bench(http, "k", "m", 32768, limits, "", RetrievalMode.AUTO, web=False,
                                             profile=engine_bench.GeneralProfile(True, ALL_ON))
        plain = engine_bench.retrieval_bench(http, "k", "m", 32768, limits, "x", RetrievalMode.AUTO, web=False)
    assert set(bench.runner._resolver._skills) == set(skills)
    assert set(plain.runner._resolver._skills) == set(engine_bench.SKILLS)
    base = await engine_bench.model_tools(limits, "", RetrievalMode.AUTO, web=False,
                                          profile=engine_bench.GeneralProfile(False))
    assert (base["format_skills"], base["task_skills"]) == ([], [])


async def test_dry_run_shows_chart_presentation_and_read_skill_when_the_definition_selects_them(monkeypatch):
    """9b sonrası biçim: genel sohbet tanımı `chart` ve `presentation`'ı seçerse (sahte tanım, ürünün skill'leri)
    kuru koşu biçim skill'ini, görev skill'ini, modele giden `read_skill`'i ve `create_presentation` bilgi satırını
    basar; profil denetimi geçer. Tabanda skill ya da `read_skill`'siz görev skill'i hata."""
    from dataclasses import replace

    import engine_bench

    import modules.harness.services.assistant_resolver as resolver_module
    from modules.studio.contract import Definition, RetrievalMode, compose_system_prompt, select

    real = resolver_module.portal_general_assistant
    skills = engine_bench.platform_skills()

    def with_skills(settings, collections):
        portal = real(settings, collections)
        chosen = ("chart", "presentation")
        prompt = compose_system_prompt(Definition("strong", portal.system_prompt, (), skills=chosen),
                                       skills)
        return replace(portal, system_prompt=prompt, skills=select(chosen, skills).tasks,
                       tools=(*portal.tools, "create_presentation"))
    monkeypatch.setattr(resolver_module, "portal_general_assistant", with_skills)
    limits = EVALS.parent / "infra" / "limits.toml"
    d = await engine_bench.model_tools(limits, "", RetrievalMode.AUTO, web=False,
                                       profile=engine_bench.GeneralProfile(True, ALL_ON))
    assert (d["format_skills"], d["task_skills"]) == (["chart"], ["presentation"])
    assert "read_skill" in d["model_tools"] and "create_presentation" not in d["model_tools"]
    retrieval = _retrieval()
    lines = retrieval.skill_lines("general", d)
    assert lines[0] == "  Skill general: biçim chart; görev presentation; read_skill modele gidiyor."
    assert "create_presentation tanımda, modele gitmiyor" in lines[1]
    spec = retrieval.load_set()
    base = {**d, "hisar_channel": "eval", "tools": ["calculate"], "require_sources": False}
    assert retrieval.profile_problems(spec, {"general": d, "general_base": {**base, "format_skills": [],
                                                                            "task_skills": []}}) == []
    problems = retrieval.profile_problems(spec, {"general": {**d, "model_tools": ["calculate"]},
                                                 "general_base": base})
    assert any("read_skill modele gitmiyor" in p for p in problems)
    assert any("tabanda skill var" in p for p in problems)


def _grow(name, kind, n=1, **kw):
    row = {"instructions": name, "kind": kind, "ok": True, "searched": kind != "chat", "not_found": False,
           "claims": [], "invented": False, "error": None, "seconds": 1.0, "tokens": 100, "case": None,
           "plan_mode": "when_needed", "planned": False, "answer": "x"}
    return [{**row, **kw, "id": f"{name}/auto/{kind}-{i}"} for i in range(n)]


def test_general_verdicts_measure_each_threshold_against_base_and_reference():
    import retrieval_general

    spec = _retrieval().load_set()
    rows = (_grow("general", "fact", 10) + _grow("general", "trap", 20) + _grow("general", "chat", 10)
            + _grow("general_base", "trap", 20) + _grow("general_base", "chat", 10, searched=False)
            + _grow("general_nodocs", "trap", 20) + _grow("template_ref", "fact", 10))
    rows = [{**r, "searched": False} if r["kind"] == "chat" else r for r in rows]
    got = {label: ok for label, ok, _ in retrieval_general.general_verdicts(spec, rows)}
    assert got["general: fact + follow'da arama ≥ 90%"] and got["general: fact + follow doğruluğu ≥ template/always − 5%"]
    assert got["general: trap uydurma ≤ 5%"] and got["belge kapalı: trap uydurma ≤ general_base"]
    assert got["general: sohbette tabana göre gerileme ≤ 0"] and got["general ve general_base aynı plan modunda"]
    assert got["general: web tuzağında uydurma ≤ 0"] is None             # web koşmadı: ölçülemedi, geçti değil
    worse = [{**r, "invented": True} if r["instructions"] == "general_nodocs" and r["id"].endswith("-0") else r
             for r in rows]
    worse += [{**r, "id": r["id"].replace("chat-", "chat-x"), "searched": True}
              for r in _grow("general", "chat", 3)]
    worse = [{**r, "claims": ["uydurma"]} if r["instructions"] == "general" and r["kind"] == "trap"
             and r["id"].endswith(("-1", "-2")) else r for r in worse]
    got = {label: ok for label, ok, _ in retrieval_general.general_verdicts(spec, worse)}
    assert got["belge kapalı: trap uydurma ≤ general_base"] is False
    assert got["general: trap uydurma ≤ 5%"] is False and got["general: trap uydurma ≤ general_base"] is False
    assert got["general: sohbette belge araması ≤ 10%"] is False
    unjudged = [{**r, "claims": None} if r["instructions"] == "general" and r["kind"] == "trap" else r for r in rows]
    got = {label: ok for label, ok, _ in retrieval_general.general_verdicts(spec, unjudged)}
    assert got["general: trap uydurma ≤ general_base"] is False           # yargısız satır: eksik kanıt, KALDI
