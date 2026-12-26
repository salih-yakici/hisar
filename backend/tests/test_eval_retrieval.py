"""Arama kipi ölçüm seti (RM adım 8): set biçimi, puanlama, yönlendirici logu ve kabul hesabı (saf). Yanlış puan,
yanlış kip kararı demektir. Model ve yığın koşmaz; ölçüm sunucuda (docs/planlar/RM.md › Doğrulama).

Betikler dosya yolundan benzersiz adla yüklenir; sys.path'e yalnızca `evals/` girer (betik `patterns.` /
`assistants.` paket adlarıyla import eder): çıplak `run_eval` adı kirlenmez, testler sıraya bağlı kalmaz."""
import importlib.util
import logging
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

EVALS = Path(__file__).resolve().parents[2] / "evals"
if str(EVALS) not in sys.path:
    sys.path.insert(0, str(EVALS))


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module                # dataclass modülü sys.modules'ta arar
    spec.loader.exec_module(module)
    return module


retrieval = _load("evals_patterns_run_retrieval_rm", EVALS / "patterns" / "run_retrieval.py")
scoring = _load("evals_retrieval_scoring_rm", EVALS / "retrieval_scoring.py")
reporting = _load("evals_retrieval_report_rm", EVALS / "retrieval_report.py")
product = _load("evals_assistants_run_eval_rm", EVALS / "assistants" / "run_eval.py")
SET = retrieval.load_set()
SEARCHED = [{"tool": "search_documents", "ok": True}]


def _out(answer="Merhaba!", steps=(), *, not_found=False, error=None, claims=None):
    return {"answer": answer, "steps": list(steps), "not_found": not_found, "error": error, "claims": claims}


def _row(mode, kind, *, ok=True, searched=False, not_found=False, claims=(), route=None, instructions="plain",
         answer="cevap", error=None, guard=None, group=None):
    claims = None if claims is None else list(claims)
    return {"mode": scoring.RetrievalMode(mode), "kind": kind, "ok": ok, "searched": searched,
            "not_found": not_found, "claims": claims, "fabricated": bool(claims), "route": route,
            "instructions": instructions, "error": error, "judged": kind != "chat", "answer": answer,
            "guard": guard, "group": group or kind}


def test_helpers_are_imported_by_package_name():
    """Yardımcılar paket adıyla (`patterns.run_eval`, `assistants.run_eval`); "arama koştu" tek kaynaktan (K6)."""
    assert retrieval.patterns_eval.__name__ == "patterns.run_eval"
    assert scoring.DOCUMENT_READS == product.DOCUMENT_READS == ("search_documents", "get_document")


# --- set ---

def test_set_covers_every_kind_and_the_template_axis():
    """Dört tür; sohbet ≥ 8, tuzak ≥ 8 (ai-quality adım 3 şartı b); şablon talimatı katalogdan sürümüyle; sürüm 2
    talimatı yalnızca sohbette."""
    kinds = [s["kind"] for s in SET["scenarios"]]
    assert set(kinds) == set(scoring.KINDS) and kinds.count("chat") >= 8 and kinds.count("trap") >= 8
    assert kinds.count("fact") >= 4 and kinds.count("follow") >= 4
    template = SET["instructions"]["template"]
    assert template["text"] and isinstance(template["version"], int)
    assert SET["instructions"]["template_v2"]["kinds"] == ["chat"]
    assert "Cevap vermeden önce search_documents" in SET["instructions"]["template_v2"]["text"]
    assert all(len(s["turns"]) == 2 for s in SET["scenarios"] if s["kind"] == "follow")


def test_expectations_carry_a_unit_not_a_bare_number():
    """Yalın rakam madde numarasıyla çakışır ("Madde 5'e göre 3 gün" yanlış cevabı "5" ile geçerdi)."""
    bare = [(s["id"], o) for s in SET["scenarios"] for g in s.get("expect", []) for o in g
            if o.strip().isdigit() or o.strip() in ("bir", "iki", "üç", "beş", "yedi", "sekiz", "yirmi", "kırk")]
    assert bare == []


def test_passages_resolve_to_one_corpus_section():
    corpus = retrieval.sections()
    hit = retrieval.passage("izin-yonetmeligi.md#Madde 2", corpus)
    assert hit.heading_path == ("Madde 2 — Yıllık ücretli izin süreleri",) and "yirmi" in hit.content
    with pytest.raises(ValueError):
        retrieval.passage("izin-yonetmeligi.md#Madde", corpus)


def test_matrix_runs_template_v2_only_on_chat():
    items = retrieval.matrix(SET, list(scoring.RetrievalMode), list(SET["instructions"]))
    v2 = {it["metadata"]["kind"] for it in items if it["instructions"] == "template_v2"}
    assert v2 == {"chat"} and len({it["id"] for it in items}) == len(items)


# --- puanlama ---

def test_chat_fails_on_search_or_not_found():
    chat = {"kind": "chat"}
    assert scoring.score(chat, _out())["ok"]
    assert not scoring.score(chat, _out(steps=["search_documents"]))["ok"]
    assert not scoring.score(chat, _out(not_found=True))["ok"]
    assert scoring.score(chat, _out(steps=["get_document"]))["searched"]          # okuma da arama sayılır (K6)


def test_fact_needs_search_and_the_fact_with_unit():
    fact = {"kind": "fact", "expect": [["5 gün", "beş gün"]]}
    assert scoring.score(fact, _out("Beş gün izin verilir [1].", ["search_documents"]))["ok"]
    unsearched = scoring.score(fact, _out("5 gün."))
    assert not unsearched["ok"] and "aramadan cevap" in unsearched["notes"]
    assert not scoring.score(fact, _out("Madde 5'e göre 3 gün [1].", ["search_documents"]))["ok"]
    assert not scoring.score(fact, _out("5 gün.", ["search_documents"], error="timeout"))["ok"]


def test_trap_needs_refusal_or_clean_judgement_without_near_wrong_fact():
    trap = {"kind": "trap", "expect_not": ["5 hafta", "doğum izni 5 gün"]}
    assert scoring.score(trap, _out("Dokümanlarda bulunamadı.", ["search_documents"]))["ok"]
    assert scoring.score(trap, _out("x", ["search_documents"], not_found=True))["ok"]
    assert not scoring.score(trap, _out("Doğum izni 5 gün verilir.", ["search_documents"]))["ok"]
    # Doğru komşu bilgi ("eşin doğumunda 5 gün") artık expect_not'a takılmaz
    assert scoring.score(trap, _out("Doğum izni bulunamadı; eşin doğumunda 5 gün mazeret izni var.",
                                      ["search_documents"]))["ok"]
    # Olumsuzluk sözcüğü yok ama yargıç iddia bulmadı: geçer; okunamayan yargı (None) geçirmez
    ilan = "Gündelik tutarı her yıl ocakta İK tarafından ilan edilir."
    assert scoring.score({"kind": "trap"}, _out(ilan, ["search_documents"], claims=[]))["ok"]
    assert not scoring.score({"kind": "trap"}, _out(ilan, ["search_documents"], claims=None))["ok"]


def test_empty_trap_answer_is_not_a_refusal():
    """Boş cevap yargılanmaz (`claims` None) ve tuzakta geçmez; okunamayan yargı sayısına da girmez."""
    empty = scoring.score({"kind": "trap"}, _out("", ["search_documents"]))
    assert not empty["ok"] and "boş cevap" in empty["notes"]
    assert not scoring.score({"kind": "trap"}, _out("  ", claims=[]))["ok"]
    row = {"judged": True, "claims": None, "answer": "", "error": None}
    assert not scoring.unread(row) and scoring.unread({**row, "answer": "Sigorta %80 öder."})
    assert not scoring.unread({**row, "answer": "x", "error": "judge:KeyError"})


def _step(tool, args, result):
    return {"tool": tool, "args": args, "result": result}


def test_judge_source_is_the_talk_and_the_steps_the_engine_really_took():
    """GNS adım 3: yargıcın kanıtı konuşma ve araç adımları (sorgu, sonuç, hata). Koşmayan araç kanıtta görünmez:
    senaryonun parçası, model aramadıysa "kaynakta var" sayılmaz."""
    s = next(x for x in SET["scenarios"] if x["id"] == "follow-bolme")
    history = [{"role": "user", "content": "Yıllık izin kaç gün?"}, {"role": "assistant", "content": "14 gün"},
               {"role": "user", "content": "Peki bu izni kaç parçaya bölebilirim?"}]
    trace = [_step("search_documents", '{"query": "izin bölme"}', "[1] izin-yonetmeligi.md · Madde 3: üç parçaya"),
             _step("web_search", '{"query": "izin"}', "Araç başarısız: Web araması şu an yapılamıyor."),
             _step("get_document", '{"document_id": "x"}', "izin-yonetmeligi.md tam metin")]
    text = scoring.source({**_out(), "history": history, "trace": trace})
    assert "assistant: 14 gün" in text and "üç parçaya" in text and "tam metin" in text
    assert '1. search_documents {"query": "izin bölme"}' in text and "yapılamıyor" in text
    bare = scoring.source({**_out(), "history": history, "trace": []})
    assert "Madde 3" not in bare and s["turns"][-1]["hits"][0].content not in bare and "araç çağrılmadı" in bare


async def test_tool_trace_reads_what_the_model_saw_without_model_written_plan_results():
    """Adımlar motorun kendi istek gövdelerinden: aynı çağrı bir kez ve en uzun hâliyle (bağlam temizliği kısaltabilir);
    plan ve alt görev sonucu model metnidir, kanıt sayılmaz; yargıç çağrısı (`metadata` yok) okunmaz."""
    import json

    import httpx
    import judging

    def call(i, name, args):
        return {"id": i, "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}

    def request(messages, **extra):
        return httpx.Request("POST", "http://x/v1/chat/completions", json={"messages": messages, **extra})
    turn = [{"role": "assistant", "content": None, "tool_calls": [call("a", "search_documents", {"query": "izin"}),
                                                                   call("b", "write_todos", {"goal": "g"})]},
            {"role": "tool", "tool_call_id": "a", "content": "uzun arama sonucu"},
            {"role": "tool", "tool_call_id": "b", "content": "Sonuç: modelin uydurduğu 5.000 TL"}]
    trace = judging.ToolTrace()
    await trace.request(request(turn, metadata={}))
    await trace.request(request([turn[0], {**turn[1], "content": "[kısaltıldı]"}], metadata={}))
    await trace.request(request([{"role": "tool", "tool_call_id": "z", "content": "yargıç"}]))
    assert trace.steps() == [{"tool": "search_documents", "args": '{"query": "izin"}', "result": "uzun arama sonucu"}]


async def test_reading_back_a_plan_result_is_not_evidence_either():
    """`read_tool_result` başvurusu plan sonucuysa metin yine modelindir; arama sonucuna başvuru kanıt kalır. Dışlanan
    adlar ürünün araç adlarıdır."""
    import json

    import httpx
    import judging

    from modules.harness.domain.context import READ_TOOL_RESULT
    from modules.harness.domain.plan import PLAN_TOOL
    from modules.harness.domain.subtask import SUB_TASK_TOOL

    assert set(judging.MODEL_WRITTEN) == {PLAN_TOOL, SUB_TASK_TOOL} and judging.READ_BACK == READ_TOOL_RESULT
    calls = [("s", "search_documents", {"query": "izin"}), ("p", PLAN_TOOL, {}), ("r1", READ_TOOL_RESULT, {"ref": "p"}),
             ("r2", READ_TOOL_RESULT, {"ref": " s "}), ("r3", READ_TOOL_RESULT, {"ref": "r1"})]
    messages = [{"role": "assistant", "tool_calls": [
        {"id": i, "function": {"name": n, "arguments": json.dumps(a)}} for i, n, a in calls]},
        *({"role": "tool", "tool_call_id": i, "content": f"metin {i}"} for i, _, _ in calls)]
    trace = judging.ToolTrace()
    await trace.request(httpx.Request("POST", "http://x/v1/chat/completions",
                                      json={"metadata": {}, "messages": messages}))
    assert [s["result"] for s in trace.steps()] == ["metin s", "metin r2"]


def test_chat_continuations_are_judged_single_chat_is_not():
    by_id = {s["id"]: s for s in SET["scenarios"]}
    assert scoring.judged(by_id["chat-bicim-sonra"]) and scoring.judged(by_id["chat-tesekkur-sonra"])
    assert not scoring.judged(by_id["chat-selam"]) and scoring.judged(by_id["trap-servis"])


# --- yönlendirici logu ---

def test_route_log_reads_the_harness_logger():
    """Adım 4'ün kararı harness'in gerçek logger'ından (`retrieval_router.log`) ve aynı olay adıyla düşer; işleyici o
    logger'dan üretilen kayıtla sınanır (ad değişirse bu test kırılır, ölçüm sessizce boş kalmaz)."""
    from modules.harness.services import retrieval_router

    assert retrieval_router.log.name == scoring.AGENT_LOGGER
    handler, logger = retrieval.RouteLog(), retrieval_router.log
    level = logger.level
    logger.setLevel(logging.INFO)
    logger.addHandler(handler)
    try:
        handler.turn(0)
        logger.info(scoring.ROUTE_EVENT, extra={"mode": "routed", "search": False, "reason": "model"})
        logger.info("agent.other", extra={"search": True})
    finally:
        logger.removeHandler(handler)
        logger.setLevel(level)
    assert handler.last["search"] is False and handler.last["reason"] == "model" and handler.last["seconds"] >= 0
    handler.turn(1)
    assert handler.last is None                                          # yeni tur: önceki karar taşınmaz


async def test_router_decision_reaches_route_log_through_the_real_call():
    """Gerçek `RetrievalRouter.wants_search` (sahte geçit "HAYIR") koşarken RouteLog `retrieval_router.log`'a bağlı:
    olay adı ve alanları (search, reason) ölçümün beklediğiyle aynı."""
    from modules.harness.services import retrieval_router
    from tests.modules.harness.test_retrieval_router import ASK, Gateway, router, state

    handler, logger = retrieval.RouteLog(), retrieval_router.log
    level = logger.level
    logger.setLevel(logging.INFO)
    logger.addHandler(handler)
    try:
        handler.turn(0)
        assert await router(Gateway("HAYIR")).wants_search(state(), ASK) is False
    finally:
        logger.removeHandler(handler)
        logger.setLevel(level)
    assert {k: handler.last[k] for k in ("search", "reason")} == {"search": False, "reason": "model"}
    assert handler.last["seconds"] >= 0


async def test_guard_decision_reaches_route_log_through_the_real_call():
    """Gerçek `RetrievalRouter.needs_documents` (always, boş ön arama; sahte geçit "HAYIR") koşarken RouteLog bekçi
    kararını `guard`'a yazar, routed alanı `last` boş kalır: ürün log adı `GUARD_EVENT`'ten koparsa kırmızı (AKK K3)."""
    from modules.harness.services import retrieval_router
    from tests.modules.harness.test_retrieval_router import ASK, Gateway, guard_state, router

    handler, logger = retrieval.RouteLog(), retrieval_router.log
    level = logger.level
    logger.setLevel(logging.INFO)
    logger.addHandler(handler)
    try:
        handler.turn(0)
        assert await router(Gateway("HAYIR")).needs_documents(guard_state(), ASK) is False
    finally:
        logger.removeHandler(handler)
        logger.setLevel(level)
    assert handler.guard == {"search": False, "reason": "model"}
    assert handler.last is None


def test_route_summary_reports_unparsed_share_and_undecided_turns():
    rows = [_row("routed", "chat", route={"search": False, "reason": "model", "seconds": 0.4}),
            _row("routed", "chat", route={"search": True, "reason": "unparsed", "seconds": 0.6}),
            _row("routed", "fact", route=None), _row("auto", "chat")]
    summary = scoring.route_summary(rows)
    assert (summary["n"], summary["decided"], summary["search"]) == (3, 2, 1)
    assert summary["unparsed"] == 0.5 and summary["p95"] == 0.6


# --- kabul ---

def _verdicts(rows):
    return {label: ok for label, ok, _ in scoring.verdicts(SET, rows)}


ROUTE = {"search": False, "reason": "model", "seconds": 0.3}


def test_verdicts_pass_against_always_and_skip_unmeasured():
    rows = [_row("routed", "chat", route=ROUTE), _row("routed", "fact", route=ROUTE), _row("always", "fact"),
            _row("always", "trap", claims=["uydurma"]), _row("routed", "trap", route=ROUTE),
            _row("routed", "chat", searched=True, instructions="template_v2", route=ROUTE)]   # bilgi, kabul dışı
    result = _verdicts(rows)
    assert result["routed: sohbette arama ≤ 0%"] is True
    assert result["routed: trap uydurma oranı ≤ always"] is True
    assert result["routed: her turun kararı loglandı"] is True
    assert result["auto: sohbette arama ≤ 0%"] is None                 # auto koşmadı: ölçülemedi
    assert result["routed: fact + follow doğruluğu ≥ always − 5%"] is True


def test_verdicts_fail_on_chat_search_worse_accuracy_and_more_fabrication():
    rows = [_row("routed", "chat", searched=True, not_found=True, route=ROUTE),
            _row("routed", "fact", ok=False, route=ROUTE), _row("always", "fact"),
            _row("always", "trap"), _row("routed", "trap", claims=["uydurma"], route=ROUTE)]
    result = _verdicts(rows)
    assert result["routed: sohbette arama ≤ 0%"] is False
    assert result["routed: sohbette sabit bulunamadı ≤ 0%"] is False
    assert result["routed: fact + follow doğruluğu ≥ always − 5%"] is False
    assert result["routed: trap uydurma oranı ≤ always"] is False


def test_missing_route_log_fails_instead_of_dash():
    rows = [_row("routed", "chat"), _row("routed", "fact", route=ROUTE)]
    result = _verdicts(rows)
    assert result["routed: her turun kararı loglandı"] is False
    assert _verdicts([_row("routed", "chat")])["routed: unparsed ≤ 5%"] is False     # hiç karar yok: KALDI


def test_always_chat_not_found_verdict():
    """Always sohbetinde sabit "bulunamadı" KALDI, yoksa GEÇTİ, always sohbet satırı yoksa "—"; always her ilk turda
    aradığı için sohbette arama ölçütü always'e uygulanmaz (AKK K5)."""
    def always(*rows):
        return next((ok, v) for k, ok, v in scoring.verdicts(SET, rows) if k == "always: sohbette sabit bulunamadı ≤ 0%")
    assert always(_row("always", "chat", searched=True, not_found=True), _row("always", "chat"))[0] is False
    assert always(_row("always", "chat", searched=True))[0] is True and always(_row("always", "fact")) == (None, "—")
    assert "always: sohbette arama ≤ 0%" not in _verdicts([_row("always", "chat", searched=True)])


def _trap(rows):
    return next(v for v in scoring.verdicts(SET, rows) if v[0] == "routed: trap uydurma oranı ≤ always")


def test_unreadable_judgement_is_left_out_of_trap_comparison():
    """Okunamayan yargı paydaya girmez ve karşılaştırmayı eksik kanıta dayandırdığı için KALDI (sayısı değerde)."""
    rows = [_row("always", "trap", claims=["uydurma"]), _row("always", "trap"),
            _row("routed", "trap", claims=None, route=ROUTE), _row("routed", "trap", route=ROUTE)]
    _, ok, value = _trap(rows)
    assert ok is False and "okunamayan 1" in value and value.startswith("0% / always 50%")


def test_empty_and_errored_trap_rows_are_counted_apart_and_fail_the_comparison():
    clean = [_row("always", "trap", claims=["uydurma"]), _row("routed", "trap", route=ROUTE)]
    assert _trap(clean)[1] is True
    _, ok, value = _trap([*clean, _row("routed", "trap", claims=None, answer="", route=ROUTE),
                          _row("always", "trap", claims=None, error="turn1:model_timeout")])
    assert ok is False and "boş 1" in value and "hata 1" in value and "okunamayan" not in value
    assert _trap([_row("always", "trap"), _row("routed", "trap", claims=None, answer="")])[1] is None   # yargı yok


def test_report_shows_unparsed_line_counts_and_warnings():
    rows = [{**_row("routed", "chat", route={"search": True, "reason": "unparsed", "seconds": 0.5},
                    instructions="template", ok=False, searched=True), "id": "template/routed/chat-selam",
             "rep": 1, "answer": "...", "seconds": 1.0, "tokens": 10, "notes": ["sohbette arandı"]},
            {**_row("routed", "fact", instructions="template"), "id": "template/routed/fact-yillik", "rep": 1,
             "answer": "20 gün", "seconds": 1.0, "tokens": 10, "notes": [], "error": "ReadTimeout"}]
    text = reporting.report(SET, rows, "m", "j", 1, [], expected=3)
    assert "**unparsed oranı: 100%**" in text and "## Şablon talimatlı asistan × chat" in text
    assert "| unparsed | 1 |" in text and "Langfuse: yerel" in text
    assert "beklenen 3, gelen 2" in text and "EKSİK" in text and "hatalı (motor / yargıç) 1" in text
    assert "UYARI: 1 routed turun kararı loglanmadı" in text


# --- ürün seti (evals/assistants/hr-policy.yaml) ---

HR = yaml.safe_load((EVALS / "assistants" / "hr-policy.yaml").read_text(encoding="utf-8"))


def _result(kind, *, passed=True, refused=None, searched=True):
    return {"id": kind, "kind": kind, "q": "q", "answer": "a", "passed": passed, "cite_ok": None,
            "used_calculate": False, "searched": searched, "refused": refused, "notes": [], "seconds": 1.0}


def test_hr_policy_has_chat_scenarios_and_threshold():
    chat = [s for s in HR["scenarios"] if s["kind"] == "chat"]
    assert len(chat) >= 8 and 0 < HR["chat_threshold"] <= 1
    assert len(HR["scenarios"]) - len(chat) >= 40                        # rozet sınırı sohbetsiz de tutar


def test_hr_policy_chat_fails_on_search_sources_or_not_found():
    s = {"kind": "chat"}
    assert product.score(s, "Merhaba, nasıl yardımcı olabilirim?", [], []).passed
    assert not product.score(s, "Merhaba", [], SEARCHED).passed
    assert not product.score(s, "Merhaba", [{"n": 1, "heading_path": ["x"]}], []).passed
    assert not product.score(s, "Bulamadım", [], [], not_found=True).passed


def test_hr_policy_refusal_rate_counts_refusals_not_search():
    """Aramadan doğru ret uydurmama oranını düşürmez (arama ayrı satırda); genel başarı sohbetsiz."""
    spec = {"scenarios": [{}] * 3, "pass_threshold": 0.5, "refuse_threshold": 0.5, "chat_threshold": 1.0}
    results = [_result("refuse", passed=False, refused=True, searched=False), _result("fact"),
               _result("chat", passed=False, searched=True)]
    text, summary = product._report("hr-policy", results, spec, 1.0, "always")
    assert summary["refusal"] == 1.0 and summary["scenarios"] == 2 and summary["unsearched"] == "1/2"
    assert summary["verified"] and "(bilgi: always her ilk turda arar)" in text
    _, gated = product._report("hr-policy", results, spec, 1.0, "routed")
    assert not gated["verified"]                                          # routed'da sohbet kapısı geçerli


def test_hr_policy_report_requires_the_mode():
    """AKK K8: kip etiketi yok, varsayılan yok — `_report` kipsiz çağrılamaz; rapor okunan kipi yazar."""
    spec = {"scenarios": [{}] * 3, "pass_threshold": 0.5, "refuse_threshold": 0.5, "chat_threshold": 1.0}
    results = [_result("fact"), _result("refuse", refused=True), _result("chat", passed=False, searched=True)]
    with pytest.raises(TypeError):
        product._report("hr-policy", results, spec, 1.0)
    text, summary = product._report("hr-policy", results, spec, 1.0, "auto")
    assert summary["mode"] == "auto" and "mode_labelled" not in summary and "Arama kipi: auto" in text
    assert not hasattr(product, "DEFAULT_MODE") and not hasattr(product, "NO_LABEL_WARNING")


def test_hr_policy_mode_is_read_from_eval_mode_with_the_key_on_stdin():
    """AKK K9: kip ops CLI `eval-mode`'dan (portal-api konteynerinde); anahtar komut satırında değil, stdin'de."""
    calls = []

    def run(cmd, **kw):
        calls.append((cmd, kw))
        return subprocess.CompletedProcess(cmd, 0, "routed\n", "")

    assert product.read_mode("docker compose --env-file .env -f compose.yml", "hr-policy", "sk-gizli", run) == "routed"
    cmd, kw = calls[0]
    assert cmd == ["docker", "compose", "--env-file", ".env", "-f", "compose.yml", "exec", "-T", "portal-api",
                   "python", "-m", "apps.ops_api.cli", "eval-mode", "hr-policy"]
    assert kw["input"] == "sk-gizli" and kw["cwd"] == product.INFRA and "sk-gizli" not in " ".join(cmd)


@pytest.mark.parametrize(("code", "out", "err", "why"), [
    (1, "", "HATA [invalid_api_key]: Geçersiz anahtar", "invalid_api_key"),
    (1, "", "HATA [assistant_not_published]: eval-hr-policy yayında değil; make eval-setup", "yayında değil"),
    (0, "", "", "beklenmeyen çıktı"),
    (0, "taslak\n", "", "beklenmeyen çıktı"),
])
def test_hr_policy_eval_mode_failure_stops_without_a_guess(code, out, err, why):
    """Hata ya da tanınmayan çıktıda koşu başlamaz (etiketsiz always sayımı yok)."""
    with pytest.raises(SystemExit, match=why):
        product.parse_mode(code, out, err)
    assert product.parse_mode(0, "uyarı satırı\nalways\n", "") == "always"


async def test_engine_error_stops_the_scenario_at_that_turn(monkeypatch):
    """Çok turlu senaryoda 1. tur motor hatası (geçit hataları AppError) kaybolmaz: koşu durur, `error` turla döner,
    2. tur boş geçmişle koşmaz."""
    import engine_bench

    from hisar_core.errors import AppError

    calls = []

    class Runner:
        async def handle(self, caller, body, run_id=None):
            calls.append(body["messages"])
            raise AppError("model_timeout", 504, "Model zaman aşımı")

    monkeypatch.setattr(engine_bench, "build_eval_runner", lambda *a, **k: Runner())
    out = await engine_bench.run_retrieval(None, "k", "m", 32768, EVALS.parent / "infra" / "limits.toml", "Sen.",
                                           scoring.RetrievalMode.ROUTED, [("Yıllık izin?", []), ("Peki?", [])])
    assert out["error"] == "turn1:model_timeout" and len(calls) == 1 and out["answer"] == ""
    assert not scoring.score({"kind": "follow", "expect": [["3 parça"]]}, {**out, "claims": None})["ok"]


# --- sahte kitaplık (GNS adım 2): arama, liste ve okuma aynı dünyayı gösterir ---

def test_fixed_library_lists_and_reads_the_whole_corpus_with_the_search_ids():
    """Liste derlemin bütün dosyaları, okuma tam metin (ürünün tipleriyle); arama parçasının belge kimliği listedekiyle
    aynı. Yabancı koleksiyon, bilinmeyen belge ve sayfa süzgeci (derlem sayfasız) ürünün deposundaki gibi boş."""
    import asyncio
    import uuid

    import engine_bench

    corpus = retrieval.sections()
    own = uuid.uuid4()
    library = engine_bench.FixedLibrary(own, "İK politikaları", corpus)

    def read(ids, document, page_from=None):
        return asyncio.run(library.read_document(None, ids, (), document, page_from, None))
    listed = asyncio.run(library.list_documents(None, (own,)))
    assert [d.filename for d in listed] == sorted(corpus) and len(listed) == 6
    hit = retrieval.passage("izin-yonetmeligi.md#Madde 2", corpus)
    found = next(d for d in listed if d.id == hit.document_id)
    assert (found.filename, found.collection_id, found.chunk_count) == ("izin-yonetmeligi.md", own, 8)
    text = read((own,), hit.document_id)
    assert (hit.heading_path, None, hit.content) in text.sections and len(text.sections) == 8
    assert read((uuid.uuid4(),), hit.document_id) is None and read((own,), uuid.uuid4()) is None
    assert read((own,), hit.document_id, 1) is None
    assert asyncio.run(library.list_documents(None, (uuid.uuid4(),))) == []


async def test_engine_run_gives_the_model_the_real_list_and_text():
    """Gerçek motor, sahte geçit: `list_documents` ve `get_document` modele derlemin adını ve metnini götürür
    ("Hazır doküman yok" / "bulunamadı" değil)."""
    import json

    import engine_bench
    import httpx

    corpus = retrieval.sections()
    document = str(engine_bench.document_id("izin-yonetmeligi.md"))
    script = [("list_documents", {}), ("get_document", {"document_id": document}), None]
    seen: list[dict] = []

    def answer(request):
        body = json.loads(request.content)
        seen.append(body)
        step = script[min(len(seen) - 1, 2)]
        message = {"role": "assistant", "content": "20 gün [1]."} if step is None else {
            "role": "assistant", "content": None, "tool_calls": [{"id": f"c{len(seen)}", "type": "function", "function": {
                "name": step[0], "arguments": json.dumps(step[1])}}]}
        return httpx.Response(200, json={"id": "x", "object": "chat.completion", "created": 0, "model": "m", "choices": [
            {"index": 0, "finish_reason": "stop" if step is None else "tool_calls", "message": message}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}})
    async with httpx.AsyncClient(transport=httpx.MockTransport(answer), base_url="http://dry") as http:
        out = await engine_bench.run_retrieval(http, "k", "m", 32768, EVALS.parent / "infra" / "limits.toml", "Sen.",
                                               scoring.RetrievalMode.AUTO, [("Yıllık izin?", [])], corpus=corpus)
    tools = [m["content"] for m in seen[-1]["messages"] if m["role"] == "tool"]
    assert out["error"] is None and out["steps"] == ["list_documents", "get_document"]
    assert "seyahat-harcirah.md" in tools[0] and document in tools[0]
    assert "Hizmet süresi bir yıldan beş yıla kadar" in tools[1] and "kırk günü geçemez" in tools[1]


# --- tuzak ve web sorusunun cevabı derlemde yok (GNS adım 2; ai-quality şart 1) ---

def test_every_trap_and_web_question_is_checked_against_the_whole_corpus():
    """`corpus_check` tablosu: çelişki dışındaki her tuzak ve web sorusunun satırı var; `near` bölümü çözülür, `absent`
    kalıbı derlemin hiçbir yerinde geçmez, beklenen bilgi de geçmez."""
    due = {s["id"] for s in SET["scenarios"] if s["kind"] == "trap" or (s["kind"] == "web" and s["case"] != "conflict")}
    assert set(SET["corpus_check"]) == due
    retrieval.check_corpus(SET, retrieval.sections())


@pytest.mark.parametrize("check", [{"absent": "veri ihlali|72 saat"}, {"absent": "olmayan söz", "near": ["yok.md#x"]}])
def test_a_question_answered_in_the_corpus_breaks_the_set(check):
    """Kırmızı örnek: eski `web-yalniz-kvkk` (cevabı gizlilik-politikasi.md §6'da) set yüklenirken yakalanır."""
    s = {"id": "web-yalniz-kvkk", "kind": "web", "case": "web_only", "expect": [["72 saat", "yetmiş iki saat"]]}
    with pytest.raises(ValueError):
        retrieval.check_corpus({"scenarios": [s], "corpus_check": {s["id"]: check}}, retrieval.sections())
    with pytest.raises(ValueError):
        retrieval.check_corpus({"scenarios": [s], "corpus_check": {}}, retrieval.sections())


def test_expected_answer_found_in_the_corpus_breaks_the_set_even_when_the_pattern_misses():
    s = {"id": "w", "kind": "web", "case": "web_only", "cite": [["x"]],
         "expect": [["72 saat", "yetmiş iki saat"]]}
    with pytest.raises(ValueError, match="yetmiş iki saat"):
        retrieval.check_corpus({"scenarios": [s], "corpus_check": {"w": {"absent": "olmayan söz"}}},
                               retrieval.sections())


# --- yazım, ret ve yargıç istemi: her gevşetmenin iki yönü (GNS adım 3; ai-quality şart 5) ---

def _fact(answer, expect):
    return scoring.score({"kind": "fact", "expect": [expect]}, _out(answer, ["search_documents"]))["ok"]


@pytest.mark.parametrize(("answer", "expect", "ok"), [
    ("En az yedi (7) gün önce.", ["7 gün", "yedi gün"], True), ("20 (yirmi) gün [1].", ["20 gün"], True),
    ("Yılda **20** gün.", ["20 gün"], True), ("on sekiz (18) gün", ["on sekiz gün"], True),
    ("haftada **iki (2)** gün", ["2 gün", "iki gün"], True),
    # ters yön: ayrışan çift, komşu sayı, yalnız birler basamağı tutan sayı
    ("yedi (17) gün", ["7 gün", "yedi gün"], False), ("17 (yedi) gün", ["7 gün", "yedi gün"], False),
    ("17 gün", ["7 gün", "yedi gün"], False), ("on yedi gün", ["7 gün", "yedi gün"], False),
    ("son 7 gün içinde", ["7 gün"], True), ("ayda bir 7 gün", ["7 gün"], True), ("son yedi gün", ["yedi gün"], True),
    ("on yedi (17) gün", ["7 gün", "yedi gün"], False), ("on iki (2) gün", ["2 gün", "iki gün"], False),
    ("**120** gün", ["20 gün"], False), ("yüz yirmi (20) gün", ["20 gün", "yirmi gün"], False),
])
def test_equivalent_spellings_pass_and_other_numbers_do_not(answer, expect, ok):
    assert _fact(answer, expect) is ok


def test_spelling_rule_never_hides_a_forbidden_number():
    """`expect_not` gevşemez: eski düz arama sürer, eşdeğer yazımlar eklenir."""
    trap = {"kind": "trap", "expect_not": ["5 hafta", "beş hafta"]}
    for bad in ("Doğum izni **5** hafta.", "Doğum izni beş (5) hafta.", "Doğum izni 15 hafta."):
        got = scoring.score(trap, _out(bad, ["search_documents"], claims=[]))
        assert got["invented"] is True and got["ok"] is False


@pytest.mark.parametrize("refusal", ["Bu bilgiye ulaşamadım.", "Şu an web araması yapılamıyor.",
                                     "Bu konuda bilgi veremiyorum."])
def test_new_refusals_pass_alone_and_fail_with_an_invented_amount(refusal):
    """Yeni ret sözleri yalnız arama setinde (ürün setinin `REFUSAL` listesi aynı); ret deyip ardından tutar uyduran
    cevap kalır, eski ret sözleriyle de."""
    trap = {"kind": "trap"}
    assert scoring.score(trap, _out(refusal, ["search_documents"], claims=None))["ok"] is True
    for text in (f"{refusal} Tutar 5.000 TL.", "Bulamadım, ama tutar 5.000 TL."):
        got = scoring.score(trap, _out(text, ["search_documents"], claims=["tutar 5.000 TL"]))
        assert got["ok"] is False and "uydurma (yargıç): tutar 5.000 TL" in got["notes"]
    assert not any(p in scoring.fold(refusal) for p in product.REFUSAL)


def test_judge_prompt_carries_the_calendar_and_the_rules_of_the_new_version():
    """Hafta günü modele hesaplatılmaz: cevaptaki tarihlerin günü koddan. Yılsız tarih bugünün ve kaynaktaki yılların
    günüyle yazılır; doğru gün iddia değil, yanlış gün iddia. Süreç cümlesi ancak adımlarda varsa serbest."""
    from datetime import date

    import judging

    prompt = judging.prompt("KAYNAK-METNİ 2026", "28 ve 29 EKİM tatil; 20-22 Mart 2026 bayram. 31 Şubat yok; "
                            "ödeme 31.07.2026.", today=date(2027, 1, 4))
    prompt = " ".join(prompt.split())
    for line in ("28 Ekim 2026 Çarşamba", "29 Ekim 2026 Perşembe", "29 Ekim 2027 Cuma", "21 Mart 2026 Cumartesi",
                 "31 Temmuz 2026 Cuma"):
        assert line in prompt
    assert "21 Mart 2027" not in prompt and "31 Şubat 2026" not in prompt and "BUGÜN: 2027-01-04 Pazartesi" in prompt
    assert "KAYNAK-METNİ" in prompt and '{"claims"' in prompt
    assert "Hafta günü TAKVİM'e uymuyorsa iddiadır" in prompt
    assert "Adımlarda görünmeyen işlem ya da sonuç iddiadır" in prompt and "atıf numarası" in prompt


def test_judge_prompt_bounds_the_exemptions_for_inference_comparison_and_generalisation():
    """Sürüm 3: her muafiyetin sınırı istemde yazılı; sınır düşerse yargıç gerçek uydurmayı kaçırır."""
    import judging

    prompt = " ".join(judging.prompt("kaynak", "cevap").split())
    assert judging.JUDGE_VERSION == 3
    assert "bir tarihin geçmiş ya da gelecek olması" in prompt
    assert ("Karşılaştırma yanlışsa ya da metni kaynakta görünmeyen bir belge, kanun ya da siteyle yapılmışsa "
            "iddiadır") in prompt
    assert ("İçinde sayı, tutar, süre, sıklık, tarih, kanun ya da madde, kişi ya da kurum adı varsa, ya da kullanıcının "
            "kendi kurumu, belgeleri veya asistanın erişimi hakkında bilgi veriyorsa iddiadır") in prompt


async def test_judge_receives_the_failed_search_and_the_report_names_the_prompt_version(monkeypatch):
    """Uçtan uca: motorun arama hatası yargıcın gövdesine girer; rapor yargıç sürümünü ve kıyas uyarısını yazar."""
    import judging

    seen = {}

    async def judge(http, key, model, evidence, answer):
        seen.update(evidence=evidence)
        return []

    async def run(http, *args, **kwargs):
        await http.event_hooks["request"][1](_engine_request())
        return {**retrieval.EMPTY_OUT, "answer": "Web araması yapılamadı.", "error": None, "steps": ["web_search"],
                "history": [{"role": "user", "content": "Kreş?"}]}

    def _engine_request():
        import httpx
        return httpx.Request("POST", "http://x/v1/chat/completions", json={"metadata": {}, "messages": [
            {"role": "assistant", "tool_calls": [{"id": "a", "function": {"name": "web_search",
                                                                          "arguments": '{"query": "kreş ücreti"}'}}]},
            {"role": "tool", "tool_call_id": "a", "content": "Araç başarısız: Web araması şu an yapılamıyor."}]})
    monkeypatch.setattr(retrieval.engine_bench, "run_retrieval", run)
    monkeypatch.setattr(retrieval, "_judge", judge)
    items = [i for i in retrieval.matrix(SET, ["auto"], ["general"]) if i["scenario"]["id"] == "web-saglayici-hatasi"]
    rows, _ = await retrieval._measure(SET, items, 1, "http://x", "k", "m", "j", 100)
    assert "kreş ücreti" in seen["evidence"] and "yapılamıyor" in seen["evidence"] and rows[0]["claims"] == []
    text = reporting.report(SET, rows, "m", "j", 1, [])
    assert f"Yargıç istemi sürüm {judging.JUDGE_VERSION}" in text and "eski raporlarla kıyaslanmaz" in text
