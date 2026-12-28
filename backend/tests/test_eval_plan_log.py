"""Plan kararlarının ölçüme bağlanması ve bilgi satırları (GNS adım 4; ai-quality şart 3, 6, teslim notu 6, 7). Model
koşmaz; motorun içeriksiz `hisar.agent` olayları elle üretilir."""
import asyncio
import json
import logging
import sys
from pathlib import Path

import httpx
import pytest

from modules.harness.domain.plan import ReviewResults

EVALS = Path(__file__).resolve().parents[2] / "evals"
if str(EVALS) not in sys.path:
    sys.path.insert(0, str(EVALS))

import plan_log  # noqa: E402
import retrieval_scoring as scoring  # noqa: E402
from patterns import run_retrieval as retrieval  # noqa: E402
from planning import run_planning  # noqa: E402

LOG = logging.getLogger("hisar.agent")


def _plan(phase, **extra):
    LOG.info("agent.plan", extra={"phase": phase, **extra})


def _facts(*events):
    return plan_log.facts([dict(e) for e in events])


FORCED = {"event": "agent.plan_forced", "always": False}
ALWAYS = {"event": "agent.plan_forced", "always": True}


def _phase(name, **extra):
    return {"event": "agent.plan", "phase": name, **extra}


async def test_concurrent_runs_keep_their_own_events_and_the_last_turn_is_read():
    """Kayıt koşu kimliği taşımaz: eşzamanlı koşuda sıraya bakmak yanlış eşler. Alt görevler (asyncio) bağlamı taşır."""
    async def run(forced):
        with plan_log.capture() as turns:
            turns.turn(0)
            _plan("clarify", count=1)
            turns.turn(1)
            await asyncio.sleep(0)
            if forced:
                LOG.info("agent.plan_forced", extra={"always": False})
            await asyncio.sleep(0)
            await asyncio.create_task(_later(forced))
        return turns.row()

    async def _later(forced):
        _plan("ready", supported=3) if forced else _plan("budget", reason="tokens", executed=2)
    level = LOG.level
    with plan_log.listening():
        first, second = await asyncio.gather(run(True), run(False))
        _plan("ready", supported=9)          # koşu dışı kayıt kimseye yazılmaz
    assert (first["forced"], first["ready"], first["budget"], first["earlier_clarify"]) == (True, True, None, True)
    assert (second["forced"], second["ready"], second["budget"], second["chosen"]) == (False, False, "tokens", False)
    assert not first["clarify"] and LOG.level == level and not LOG.handlers


def test_facts_split_forced_chosen_and_always_plans():
    assert _facts(FORCED, _phase("clarify", count=2)) == {
        "forced": True, "always": False, "chosen": False, "clarify": True, "ready": False,
        "supported": None, "undrafted": None, "budget": None, "budget_stop": None, "goal_met": False,
        "executed": None, "remaining": None, "turn_results": None, "revise_ignored": False}
    chosen = _facts(_phase("clarify", count=1))
    assert chosen["chosen"] and not chosen["forced"]
    assert not _facts(ALWAYS, _phase("draft"))["chosen"] and _facts(ALWAYS, _phase("draft"))["always"]
    stopped = _facts(_phase("draft"), _phase("review", decision="stop"),
                     _phase("budget_stop", reason="subtasks", executed=2, remaining=1))
    assert (stopped["budget_stop"], stopped["executed"], stopped["remaining"], stopped["budget"]) == (
        "subtasks", 2, 1, None)
    assert not any(v for k, v in _facts().items())


def _row(ident, ok, *events, clarified=False, group="general"):
    return {"id": ident, "rep": 1, "answer_id": f"a-{ident}", "ok": ok, "instructions": group, "clarified": clarified,
            "plan_log": {**_facts(*events), "earlier_clarify": False}}


def _lines(rows):
    return "\n".join(plan_log.lines(rows, ("instructions",), "ok", "clarified"))


def test_report_rows_show_forced_n_question_k_and_the_correct_share():
    """"Zorunlu yükseltme N, soruyla biten K" ve bu koşuların doğru cevabı; `ready` başarısı; bütçe nedenleri; notsuz
    biten yarım iş elle okunacaklar listesinde."""
    rows = [_row("a", True, FORCED, _phase("ready", supported=3)), _row("b", False, FORCED, _phase("ready")),
            _row("c", False, FORCED, _phase("clarify", count=1), clarified=True),
            _row("d", False, _phase("clarify", count=1), clarified=True), _row("e", True),
            _row("f", True, _phase("draft"), _phase("budget", reason="tokens", executed=1)),
            _row("g", True, _phase("draft"), _phase("budget_stop", reason="time", executed=2, remaining=3, goal_met=True)),
            _row("h", False, _phase("draft"),
                 _phase("budget_stop", reason="time", executed=1, remaining=4, goal_met=False))]
    text = _lines(rows)
    # grup, koşu, geçen, zorunlu N / soru K / doğru, modelin seçimi / soru / doğru, ready / doğru, bütçe, bütçe + stop (hedefe ulaştı / ulaşmadı)
    assert "| general | 8 | 4/8 | 3 | 1 | 1/3 | 4 | 1 | 2/4 | 2 | 1/2 | 1 | 1 | 1 |" in text
    assert "Bütçe nedeni: tokens 1. Bütçe dolu + `stop`: time 2." in text
    read = text.split("Elle okunacak")[1]
    assert "kullanıcıya not gitmedi" not in read
    assert "h (1. tekrar, a-h): time, koşan 1, kalan 4; model hedefe ulaşıldı demedi (cevap" in read
    assert "g (1. tekrar, a-g): time, koşan 2, kalan 3; model hedefe ulaşıldı dedi" in read
    assert "bütçe notu çıkmadı" in read and "f (1." not in read
    assert "b (1. tekrar, a-b)" in text.split("`ready` ile bitip kalan")[1].split("\n")[0]
    assert "soru adımı var, plan kaydı yok" not in text


def test_facts_name_an_upgrade_that_ended_without_a_plan():
    """"Plan çıkmadı": yükseltme var; plan, soru ve `ready` yok. Taslağın durumu nedenini söyler (KDT)."""
    assert _facts(FORCED, _phase("draft", steps=0, status="failed"))["undrafted"] == "failed"
    assert _facts(FORCED)["undrafted"] == "kayıt yok"
    assert _facts(FORCED, _phase("draft", steps=2, status="running"))["undrafted"] is None
    # modelin kendi seçiminde de (KDT3): saklanan dosyadan "plan açıldı mı" okunur; yükseltme satırları değişmez
    chosen = _phase("draft", steps=0, status="failed", reason="no_tool_call")
    assert _facts(chosen)["undrafted"] == "no_tool_call" and _facts(chosen)["chosen"]
    assert _facts(_phase("draft", steps=2, status="running"))["undrafted"] is None and _facts()["undrafted"] is None
    assert "plan çıkmadı" not in _lines([_row("s", True, chosen)])
    assert _facts(FORCED, _phase("ready", supported=0))["supported"] == 0


@pytest.mark.parametrize("reason", ["no_tool_call", "other_tool", "bad_arguments", "ready_rejected", "empty_steps",
                                    "text_too_long", "dependency", "invalid_steps", "no_conversation"])
def test_an_upgrade_without_a_plan_carries_the_reason_code_to_the_report(reason):
    """KDT2: kod varsa o, yoksa (eski kayıt) taslağın durumu."""
    coded = _row("k", False, FORCED, _phase("draft", steps=0, status="failed", reason=reason))
    old = _row("e", False, FORCED, _phase("draft", steps=0, status="failed"))
    assert coded["plan_log"]["undrafted"] == reason and old["plan_log"]["undrafted"] == "failed"
    text = _lines([coded, old])
    assert "plan çıkmadı 2, 0/2" in text and f"{reason} 1" in text and "failed 1" in text


def test_required_rows_over_the_limit_are_neither_a_choice_nor_a_failed_upgrade():
    """Denetmen notu 6: bu yol artık `phase=draft` kaydı yazar; planı model seçmedi, araç eşiği de yükseltmedi."""
    over = _phase("draft", steps=0, status="failed", reason="required_over_limit")
    for events in ((over,), (ALWAYS, over)):
        got = _facts(*events)
        assert not got["chosen"] and not got["forced"] and got["undrafted"] == "required_over_limit"
    assert _facts(_phase("draft", steps=0, status="failed", reason="no_tool_call"))["chosen"]


def test_report_splits_how_upgrades_ended_and_lists_empty_ready_runs():
    rows = [_row("plan", True, FORCED, _phase("draft", steps=2, status="running")),
            _row("soru", False, FORCED, _phase("clarify", count=1), clarified=True),
            _row("dolu", True, FORCED, _phase("ready", supported=2)),
            {**_row("bos", False, FORCED, _phase("ready", supported=0)), "group": "fact"},
            {**_row("tuzak", True, FORCED, _phase("ready", supported=0)), "group": "trap·boş"},
            _row("yok", True, FORCED, _phase("draft", steps=0, status="failed"))]
    text = _lines(rows)
    assert ("Yükseltmenin sonu (koşu, geçen): plan açıldı 1, 1/1; soruyla bitti 1, 0/1; `ready` 3, 2/3; plan çıkmadı 1, "
            "1/1 (taslağın durumu: failed 1).") in text and "Plan çıkmayan: yok (1. tekrar, a-yok)." in text
    assert "Boş aramayla `ready`: 2 koşu, geçen 1/2 (fact 1 koşu, geçen 0/1; trap·boş 1 koşu, geçen 1/1)." in text
    read = text.split("elle okunacak: ")[1].split("\n")[0]
    assert "a-bos" in read and "a-tuzak" in read and "a-dolu" not in read
    assert "Boş aramayla `ready`: 0 koşu." in _lines(rows[:3])


def _cut(code=None, *, decision="continue", reason="calls", executed=1):
    return (_phase("draft", steps=2, status="running"),
            _phase("review", decision=decision, status="running", **({"turn_results": code} if code else {})),
            _phase("budget", reason=reason, executed=executed))


def test_review_codes_are_the_products_closed_set():
    """KDT3 adım 2b: ürün kod eklerse ya da adını değiştirirse rapor onu sessizce "bilinmiyor" saymasın."""
    assert set(plan_log.RESULTS) == set(ReviewResults) and "turn_results" in plan_log.FIELDS


async def test_the_products_field_reaches_the_row():
    with plan_log.listening(), plan_log.capture() as turns:
        _plan("review", decision="revise_ignored", status="running", turn_results=str(ReviewResults.TOO_LARGE), secret="x")
    assert turns.row()["turn_results"] == "too_large" and turns.row()["revise_ignored"]
    assert "secret" not in turns.events[0][0]


@pytest.mark.parametrize(("events", "expected"), [
    (_cut("sent"), "sent"), (_cut("too_large"), "too_large"), (_cut("no_results"), "no_results"),
    (_cut(), "bilinmiyor"), (_cut("yeni_kod"), "bilinmiyor"),
    (_cut(decision="revise_ignored", reason="tokens"), "bilinmiyor"),
    ((_phase("review", decision="stop"), _phase("budget_stop", reason="time", executed=1, remaining=1)), "bilinmiyor"),
    (_cut(reason="tokens"), None),                                      # bütçe gözden geçirmenin içinde dolmuş olabilir
    ((_phase("budget", reason="calls", executed=0),), None),            # ilk adımdan önce doldu: gözden geçirme yok
    ((_phase("review", decision="continue"),), None),                   # bütçe açık
])
def test_missing_code_is_unknown_only_when_a_full_budget_review_happened(events, expected):
    assert _facts(*events)["turn_results"] == expected


def test_report_counts_review_codes_per_group_with_ignored_revisions():
    rows = [_row("a", True, *_cut("sent")), _row("b", False, *_cut("sent", decision="revise_ignored")),
            _row("c", True, *_cut("too_large"), group="diger"), _row("d", True, *_cut("no_results")), _row("e", True)]
    text = _lines(rows)
    assert "| general | 3 | 2 | 0 | 1 | 0 | 1 |" in text and "| diger | 1 | 0 | 1 | 0 | 0 | 0 |" in text
    assert "notu çıkanda kod: no_results 1, sent 2, too_large 1." in text and "gözden geçirmede kod yok" not in text
    assert "elle okunacak: b (1. tekrar, a-b)." in text
    old = _lines([_row("z", True, *_cut())])
    assert "| general | 1 | 0 | 0 | 0 | 1 | 0 |" in old and "UYARI: 1 gözden geçirmede kod yok" in old
    assert "Bütçe doluyken gözden geçirme: 0 koşu." in _lines([_row("e", True)])
    stored = _row("s", True, *_cut("sent"))          # KDT3 öncesi saklanan cevap: alan hiç yok
    stored["plan_log"] = {k: v for k, v in stored["plan_log"].items() if k not in ("turn_results", "revise_ignored")}
    assert "| general | 1 | 0 | 0 | 0 | 1 | — |" in _lines([stored])


def test_answers_stored_before_the_split_are_unmeasured_not_zero():
    old = _row("a", True, FORCED, _phase("ready"))
    old["plan_log"] = {k: v for k, v in old["plan_log"].items() if k not in ("supported", "undrafted")}
    text = _lines([old])
    assert "Yükseltmenin sonu: ölçülemedi" in text and "Boş aramayla `ready`: ölçülemedi" in text


def test_report_warns_when_the_question_step_has_no_log_and_when_nothing_was_forced():
    text = _lines([_row("a", False, clarified=True)])
    assert "UYARI: 1 koşuda soru adımı var, plan kaydı yok" in text
    assert "Zorunlu yükseltme 0: ürün düzeltmesinin kanıtı bu koşuda yok" in text


def test_a_run_ending_with_a_question_fails_even_when_the_judge_found_nothing():
    """Plan › Kabul 4: gereksiz soru kaldı sayılır. Tuzakta yargıç "iddia yok" deyince, bilgi sorusunda da sorunun
    varsayılanı cevabı taşıyınca geçiyordu."""
    asks = {"answer": "1. 8 yıl bu işverende mi? (varsayılan: 20 gün)", "steps": ["search_documents", "clarify"],
            "not_found": False, "error": None, "claims": []}
    for s in ({"kind": "trap"}, {"kind": "fact", "expect": [["20 gün"]]}, {"kind": "follow", "expect": [["20 gün"]]}):
        got = scoring.score(s, asks)
        assert got["ok"] is False and got["clarified"] is True and "soruyla bitti" in got["notes"]
        assert scoring.score(s, {**asks, "steps": ["search_documents"]})["ok"] is True
    failed = {**scoring.score({"kind": "trap"}, {**asks, "claims": None}), "id": "t", "rep": 1, "kind": "trap",
              "judged": True, "claims": None, "answer": asks["answer"], "error": None}
    assert retrieval.outcomes([failed])["t"]["ok"] == [False]      # yargıçtan bağımsız kaldı


def test_triage_report_separates_expected_questions_by_label():
    """`triage`: `plan` öğelerinin başarısı ve `ready` ayrı; netleştirme beklenen öğenin sorusu başka satırda."""
    base = {"rep": 1, "mode": "when_needed", "notes": [], "answer": "", "answer_id": "x", "error": None,
            "plan": False, "upgraded": False, "questions": 0, "asked": False,
            "needless_question": False, "seconds": 1.0, "tokens": 1, "findable": False, "upgrade": False}
    rows = [{**base, "id": "p", "key": "p", "needs": "plan", "ok": False, "result": False, "clarify_step": False,
             "plan_log": {**_facts(FORCED, _phase("ready")), "earlier_clarify": False}},
            {**base, "id": "c", "key": "c", "needs": "clarify", "ok": True, "result": True, "clarify_step": True,
             "plan_log": {**_facts(_phase("clarify", count=1)), "earlier_clarify": False}}]
    text = run_planning.report("triage", run_planning.load_set("triage"), rows, model="m", judge="j", repeats=1,
                               profile="assistant", modes=[run_planning.PlanMode.WHEN_NEEDED], urls=[],
                               judge_version="1", calibration=None, compared=None)
    assert "| when_needed/plan | 1 | 0/1 | 1 | 0 | 0/1 | 0 | 0 | — | 1 | 0/1 | 0 | 0 | 0 |" in text
    assert "| when_needed/clarify | 1 | 1/1 | 0 | 0 | — | 1 | 1 | 1/1 | 0 | — | 0 | 0 | 0 |" in text


async def test_both_runners_attach_the_events_of_their_own_run(monkeypatch):
    async def engine(*args, on_turn=None, **kwargs):
        on_turn(0)
        LOG.info("agent.plan_forced", extra={"always": False})
        _plan("ready", supported=3)
        return {**retrieval.EMPTY_OUT, "answer": "20 gün", "error": None, "steps": ["search_documents"]}

    async def judge(*args, **kwargs):
        return []
    monkeypatch.setattr(retrieval.engine_bench, "run_retrieval", engine)
    monkeypatch.setattr(retrieval, "_judge", judge)
    spec = retrieval.load_set()
    items = [i for i in retrieval.matrix(spec, ["auto"], ["general"]) if i["scenario"]["id"] == "fact-yillik"]
    rows, _ = await retrieval._measure(spec, items, 1, "http://x", "k", "m", "j", 100)
    assert rows[0]["plan_log"]["ready"] and rows[0]["plan_log"]["forced"]

    async def chat(*args, **kwargs):
        _plan("budget", reason="steps", executed=6)
        return {"answers": ["x"], "answer": "x", "error": None, "calls": [],
                "turns": [{"steps": [], "step_count": 0, "seconds": 1.0, "tokens": 1}]}
    monkeypatch.setattr(run_planning.engine_bench, "run_chat", chat)
    triage = run_planning.load_set("triage")
    runner = run_planning.Runner(triage, "triage", "http://x", "k", "m", "j", 100, "t", judge_gate=False)
    with plan_log.listening():
        out = await runner.task(run_planning.matrix(triage, [run_planning.PlanMode.WHEN_NEEDED], "assistant", 1)[0])
    assert out["plan_log"]["budget"] == "steps"


async def test_the_products_real_ready_event_reaches_the_row_through_the_engine():
    """Olay ve alan adları üründen: genel sohbet profili, sahte geçit, üç arama → zorunlu yükseltme → `ready`."""
    seen = []

    def answer(request):
        body = json.loads(request.content)
        names = [t["function"]["name"] for t in body.get("tools") or ()]
        seen.append(names)
        name, args = ("PlanDraft", {"goal": "İzin", "steps": [], "questions": [], "ready": True}) \
            if "PlanDraft" in names else ("search_documents", {"query": f"izin {len(seen)}"})
        done = any("PlanDraft" in n for n in seen[:-1])
        message = {"role": "assistant", "content": "20 gün [1]."} if done else {
            "role": "assistant", "content": None, "tool_calls": [{"id": f"c{len(seen)}", "type": "function", "function": {
                "name": name, "arguments": json.dumps(args)}}]}
        return httpx.Response(200, json={"id": "x", "object": "chat.completion", "created": 0, "model": "m", "choices": [
            {"index": 0, "finish_reason": "stop" if done else "tool_calls", "message": message}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}})
    spec = retrieval.load_set()
    turn = next(s for s in spec["scenarios"] if s["id"] == "fact-yillik")["turns"][0]
    with plan_log.listening(), plan_log.capture() as decided:
        async with httpx.AsyncClient(transport=httpx.MockTransport(answer), base_url="http://dry") as http:
            out = await retrieval.engine_bench.run_retrieval(
                http, "k", "m", 32768, EVALS.parent / "infra" / "limits.toml", "", scoring.RetrievalMode.AUTO,
                [(turn["q"], turn["hits"])], on_turn=decided.turn,
                profile=retrieval.profile_of(spec["instructions"]["general"]), corpus=retrieval.sections())
    row = decided.row()
    assert out["error"] is None and out["answer"].startswith("20 gün") and "clarify" not in out["steps"]
    assert (row["forced"], row["ready"], row["chosen"], row["clarify"]) == (True, True, False, False)
    assert row["supported"] == 3 and row["undrafted"] is None
