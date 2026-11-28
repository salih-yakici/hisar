"""Şef ve alt asistan ölçümünün saf parçaları (SA2 adım 5, modelsiz): alt asistana giden sorunun tamamı okunur.

Adım soruyu yalnızca ilk 200 karakteriyle tutar; tam soru alt koşunun model isteğinden (`Inflight.questions`) gelir ve
`team_bench.delegations` adımdaki önekle eşleştirir. Bozulursa uzun sorudaki bağlam (sicil, tarih) puanda görünmez ve
`questions` denetimi yanlış kırılır. Dışarı istek yok: model taşıyıcısı `httpx.MockTransport`.
"""
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import httpx
import yaml

EVALS = Path(__file__).resolve().parents[2] / "evals"
sys.path.insert(0, str(EVALS))

import team_bench  # noqa: E402
import team_eval  # noqa: E402

TEAM = yaml.safe_load((EVALS / "patterns" / team_eval.SET).read_text(encoding="utf-8"))
B03 = next(s for s in TEAM["scenarios"] if s["id"] == "b03")
LONG = ("Ayrılış süreci için zimmet kontrolü gerekiyor; çalışan Ankara ofisinde, konuşmada daha önce kalan izni de "
        "soruldu ve İK tarafı tamamlandı, şimdi yalnızca BT tarafında zimmet ve iade tarihi netleşmeli; lütfen kayda "
        "bak. Çalışan: Burak Tan, sicil S-11873, son iş günü 12 Aralık 2026.")
SHOWN = LONG[:200]                                    # adımın tuttuğu soru


def _step(question: str, slug: str = "it", steps=None) -> dict:
    return {"tool": f"assistant:{slug}", "ok": True, "arguments": {"assistant": slug, "question": question},
            "steps": steps or []}


def test_long_question_is_cut_in_the_step():
    assert len(LONG) > 200 and "S-11873" not in SHOWN and "12 Aralık" not in SHOWN


def test_delegation_question_is_the_full_one_when_it_extends_the_step():
    (d,) = team_bench.delegations([_step(SHOWN)], full={"it": ["başka bir soru", LONG]})
    assert d["question"] == LONG and d["assistant"] == "it" and d["depth"] == 1


def test_delegation_falls_back_to_the_step_question():
    for full in (None, {}, {"hr": [LONG]}, {"it": ["başka soru " + LONG]}):
        (d,) = team_bench.delegations([_step(SHOWN)], full=full)
        assert d["question"] == SHOWN, full


def test_empty_step_question_does_not_take_any_full_question():
    (d,) = team_bench.delegations([_step("")], full={"it": [LONG]})
    assert d["question"] == ""


def test_nested_delegation_uses_full_question_too():
    inner = "Hukuk tarafına soru: " + "x" * 200 + " sözleşme GS-2024-118"
    out = team_bench.delegations([_step(SHOWN, steps=[_step(inner[:200], "legal")])],
                                 full={"it": [LONG], "legal": [inner]})
    assert [(d["assistant"], d["depth"], d["question"]) for d in out] == [("it", 1, LONG), ("legal", 2, inner)]


def _out(question: str) -> dict:
    return {"card": None, "answer": "NB-1877 ve MN-0442, en geç 12 Aralık 2026.",
            "delegations": team_bench.delegations([_step(SHOWN)], full={"it": [question]})}


BASE = SimpleNamespace(passed=True, order_ok=True, forbidden_hit=[], missing_tools=[], missing_args=[],
                       missing_facts=[])


def test_b03_question_context_is_read_from_the_full_question():
    full = team_eval.team_score(B03, _out(LONG), BASE, "delegate")
    assert full["passed"] and full["team_problems"] == []
    cut = team_eval.team_score(B03, _out("eşleşmeyen"), BASE, "delegate")      # yalnızca ilk 200 karakter kalır
    assert not cut["passed"] and any(p.startswith("it sorusunda yok") for p in cut["team_problems"])


def _system(text: str) -> dict:
    return {"messages": [{"role": "system", "content": text}, {"role": "user", "content": "soru"}]}


def test_marks_point_each_instruction_to_its_assistant():
    counter = team_eval.inflight(TEAM, "delegate")
    for slug, e in TEAM["experts"].items():
        assert counter.who(_system(e["instructions"])) == (1, slug)
    assert counter.who(_system(TEAM["chief"]["instructions"])) == (0, team_bench.ROOT)
    assert counter.who(_system("Tanınmayan bir talimat.")) == (-1, None)
    marks = team_eval.team_marks(TEAM, "delegate")
    assert set(marks.values()) == {(0, team_bench.ROOT), *((1, slug) for slug in TEAM["experts"])}


def test_single_path_root_comes_from_single_instructions():
    counter = team_eval.inflight(TEAM, "single")
    assert counter.who(_system(TEAM["single"]["instructions"])) == (0, team_bench.ROOT)
    assert counter.who(_system(TEAM["chief"]["instructions"])) == (-1, None)
    assert team_eval.inflight(TEAM, "engine") is None


async def test_inflight_records_subrun_full_question_once_and_not_the_root():
    counter = team_eval.inflight(TEAM, "delegate")
    counter._inner = httpx.MockTransport(lambda request: httpx.Response(200, json={"choices": []}))

    def body(instructions: str, question: str) -> dict:
        return {"messages": [{"role": "system", "content": instructions}, {"role": "user", "content": question},
                             {"role": "user", "content": "Şu an: 2026-11-28 10:00"}]}
    async with httpx.AsyncClient(base_url="http://litellm.test", transport=counter) as http:
        for payload in (body(TEAM["experts"]["it"]["instructions"], LONG),
                        body(TEAM["experts"]["it"]["instructions"], LONG),
                        body(TEAM["chief"]["instructions"], "kök sorusu")):
            response = await http.post("/v1/chat/completions", content=json.dumps(payload))
            assert response.status_code == 200
    assert counter.questions == {"it": [LONG]}
    assert counter.peak == {1: 1, 0: 1} and counter.now == {1: 0, 0: 0}


def test_request_question_is_the_first_user_message():
    assert team_eval.request_question({"messages": [
        {"role": "system", "content": "talimat"}, {"role": "user", "content": LONG},
        {"role": "user", "content": "Şu an: 2026-11-28"}]}) == LONG
    parts = [{"type": "text", "text": "Burak Tan "}, {"type": "text", "text": "S-11873"}, "atlanır"]
    assert team_eval.request_question({"messages": [{"role": "user", "content": parts}]}) == "Burak Tan S-11873"
    assert team_eval.request_question({"messages": [{"role": "system", "content": "talimat"}]}) == ""
    assert team_eval.request_question({}) == ""
