"""Şef ve alt asistan ölçümünün saf parçaları (SA2 adım 5, modelsiz): alt asistana giden sorunun tamamı okunur.

Adım soruyu yalnızca ilk 200 karakteriyle tutar; tam soru alt koşunun model isteğinden (`Inflight.questions`) gelir ve
`team_bench.delegations` adımdaki önekle eşleştirir. Bozulursa uzun sorudaki bağlam (sicil, tarih) puanda görünmez ve
`questions` denetimi yanlış kırılır. Dışarı istek yok: model taşıyıcısı `httpx.MockTransport`.
"""
import argparse
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
import yaml

EVALS = Path(__file__).resolve().parents[2] / "evals"
sys.path.insert(0, str(EVALS))

import team_bench  # noqa: E402
import team_eval  # noqa: E402

from modules.studio.contract import RetrievalMode  # noqa: E402

TEAM = yaml.safe_load((EVALS / "patterns" / team_eval.SET).read_text(encoding="utf-8"))
B03 = next(s for s in TEAM["scenarios"] if s["id"] == "b03")
LONG = ("Ayrılış süreci için zimmet kontrolü gerekiyor; çalışan Ankara ofisinde, konuşmada daha önce kalan izni de "
        "soruldu ve İK tarafı tamamlandı, şimdi yalnızca BT tarafında zimmet ve iade tarihi netleşmeli; lütfen kayda "
        "bak. Çalışan: Burak Tan, sicil S-11873, son iş günü 12 Aralık 2026.")
SHOWN = LONG[:200]                                    # adımın tuttuğu soru


def _step(question: str, slug: str = "it", steps=None) -> dict:
    return {"tool": f"assistant:{slug}", "ok": True, "arguments": {"assistant": slug, "question": question},
            "steps": steps or []}


def test_long_question_is_cut_in_the_step_and_full_question_extends_it():
    assert len(SHOWN) == team_bench.QUESTION_SHOWN_MAX and "S-11873" not in SHOWN     # varsayım: kesilmiş adım
    (d,) = team_bench.delegations([_step(SHOWN)], full={"it": ["başka bir soru", LONG]})
    assert d["question"] == LONG and d["assistant"] == "it" and d["depth"] == 1


def test_short_step_question_is_whole_whatever_full_holds():
    """Adım sınırın altındaysa soru tamdır: başka alt koşunun aynı önekli uzun sorusu onun yerine geçmez."""
    full = {"it": ["Zimmet listesi ve iade tarihi S-1", "Zimmet listesi"]}
    (d,) = team_bench.delegations([_step("Zimmet listesi")], full=full)
    assert d["question"] == "Zimmet listesi"


def test_cut_step_prefers_exact_match_over_longer_one():
    exact = "y" * team_bench.QUESTION_SHOWN_MAX
    (d,) = team_bench.delegations([_step(exact)], full={"it": [exact + " ve devamı", exact]})
    assert d["question"] == exact


def test_cut_step_takes_first_seen_prefix_match():
    first, second = SHOWN + " birinci", SHOWN + " ikinci"
    (d,) = team_bench.delegations([_step(SHOWN)], full={"it": ["eşleşmeyen", first, second]})
    assert d["question"] == first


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


def test_unknown_path_is_an_error():
    with pytest.raises(KeyError):
        team_bench._team(TEAM, "baska")


def _modes(path: str, *mode: RetrievalMode) -> tuple[dict, list]:
    stored = team_bench._team(TEAM, path, *mode)[0]
    return stored, [stored[slug].definition.retrieval_mode for slug in TEAM["experts"]]


@pytest.mark.parametrize("path", team_eval.TEAM_PATHS)
def test_chosen_mode_reaches_every_expert_and_single_root_default_auto(path):
    """AKD: kip set içindeki her uzmanda ve single kökünde; varsayılan `auto` (SA raporlarıyla karşılaştırma)."""
    stored, experts = _modes(path, RetrievalMode.ALWAYS)
    assert experts and set(experts) == {RetrievalMode.ALWAYS}
    root = stored[team_bench.ROOT]
    if path == "single":
        assert root.definition.retrieval_mode is RetrievalMode.ALWAYS
    else:                                               # şef araçsız: kip etkisiz
        assert root.definition.tools == () and root.collection_ids == ()
    stored, experts = _modes(path)
    assert set(experts) == {RetrievalMode.AUTO}
    if path == "single":
        assert stored[team_bench.ROOT].definition.retrieval_mode is RetrievalMode.AUTO


def _parse(*argv: str) -> RetrievalMode:
    ap = argparse.ArgumentParser()
    ap.add_argument("--path", default="base")
    team_eval.add_mode_option(ap)
    return team_eval.chosen_mode(ap, ap.parse_args(argv))


def test_mode_option_defaults_to_auto_and_is_an_error_outside_team_paths():
    assert _parse() is RetrievalMode.AUTO
    assert _parse("--path", "engine", "--mode", "auto") is RetrievalMode.AUTO
    assert _parse("--path", "single", "--mode", "always") is RetrievalMode.ALWAYS
    assert _parse("--path", "delegate", "--mode", "routed") is RetrievalMode.ROUTED
    for path in ("base", "engine", "orchestrator"):
        with pytest.raises(SystemExit):
            _parse("--path", path, "--mode", "always")
    with pytest.raises(SystemExit):
        _parse("--path", "single", "--mode", "bilinmeyen")


def test_run_label_keeps_auto_names_and_suffixes_other_modes():
    assert team_eval.run_label("single", RetrievalMode.AUTO, 1) == "single-1"
    assert team_eval.run_label("single", RetrievalMode.ALWAYS, 2) == "single-always-2"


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
    counter = team_eval.inflight(TEAM, "delegate", httpx.MockTransport(lambda r: httpx.Response(200, json={})))

    def body(instructions: str, question: str) -> dict:
        return {"messages": [{"role": "system", "content": instructions},
                             {"role": "user", "content": "Şu an: 2026-11-28 10:00"}, {"role": "user", "content": question}]}
    async with httpx.AsyncClient(base_url="http://litellm.test", transport=counter) as http:
        for payload in (body(TEAM["experts"]["it"]["instructions"], LONG),
                        body(TEAM["experts"]["it"]["instructions"], LONG),
                        body(TEAM["chief"]["instructions"], "kök sorusu")):
            response = await http.post("/v1/chat/completions", content=json.dumps(payload))
            assert response.status_code == 200
    assert counter.questions == {"it": [LONG]}
    assert counter.peak == {1: 1, 0: 1} and counter.now == {1: 0, 0: 0}


def test_request_question_is_the_last_user_message():
    assert team_eval.request_question({"messages": [
        {"role": "system", "content": "talimat"}, {"role": "user", "content": "Şu an: 2026-11-28"},
        {"role": "user", "content": LONG}]}) == LONG
    tool_turn = [{"role": "system", "content": "talimat"}, {"role": "user", "content": "Şu an: 2026-11-28"},
                 {"role": "user", "content": LONG}, {"role": "assistant", "content": "", "tool_calls": []},
                 {"role": "tool", "tool_call_id": "c0", "content": "NB-1877"}]
    assert team_eval.request_question({"messages": tool_turn}) == LONG
    parts = [{"type": "text", "text": "Burak Tan "}, {"type": "text", "text": "S-11873"}, "atlanır"]
    assert team_eval.request_question({"messages": [{"role": "user", "content": parts}]}) == "Burak Tan S-11873"
    assert team_eval.request_question({"messages": [{"role": "system", "content": "talimat"}]}) == ""
    assert team_eval.request_question({}) == ""


def _reply(tool_calls=None, content: str = "") -> dict:
    msg = {"role": "assistant", "content": content}
    if tool_calls:
        msg["tool_calls"] = [{"id": f"c{i}", "type": "function", "function": {"name": n, "arguments": json.dumps(a)}}
                             for i, (n, a) in enumerate(tool_calls)]
    return {"id": "x", "object": "chat.completion", "model": "m", "created": 0,
            "choices": [{"index": 0, "message": msg, "finish_reason": "tool_calls" if tool_calls else "stop"}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}}


def _model(request: httpx.Request) -> httpx.Response:
    """Sahte model: kök uzun soruyu `it`'e sorar; `it` zimmeti arar ve cevaplar; kök birleştirir."""
    body = json.loads(request.content)
    system = " ".join(str(m.get("content") or "") for m in body["messages"] if m["role"] == "system")
    expert = any(e["instructions"][:60] in system for e in TEAM["experts"].values())
    answered = any(m["role"] == "tool" for m in body["messages"])
    if answered:
        return httpx.Response(200, json=_reply(content="NB-1877 ve MN-0442, en geç 12 Aralık 2026 (son iş günü)."))
    call = ("it__asset_lookup", {"employee_id": "S-11873"}) if expert else \
        ("ask_assistant", {"assistant": "it", "question": LONG})
    return httpx.Response(200, json=_reply([call]))


async def test_team_scenario_scores_with_the_subrun_full_question():
    """`team_scenario` sayacın tam sorularını koşuya verir: bağlantı düşerse b03 yalnızca ilk 200 karakterle puanlanır
    ve "it sorusunda yok" çıkar. Gerçek `AgentRunner`, model sahte (dışarı istek yok)."""
    counter = team_eval.inflight(TEAM, "delegate", httpx.MockTransport(_model))
    bench = SimpleNamespace(key="k", model="m")
    async with httpx.AsyncClient(base_url="http://litellm.test", transport=counter) as http:
        row = await team_eval.team_scenario(http, bench, B03, TEAM, counter, context=32768,
                                            limits=EVALS.parent / "infra" / "limits.toml",
                                            score=lambda check, calls, answer: BASE, leaked=lambda answer: False,
                                            preview=300)
    assert row["error"] is None and counter.questions.get("it") == [LONG]
    assert row["team_problems"] == [] and row["passed"], row["team_problems"]


# --- AKD adım 2: boş ön arama izi ve rapor bölümü ---------------------------------------------------------------------
EMPTY = {"tool": "search_documents", "ok": True, "empty": True}
MCP = {"tool": "mcp:legal/contract_search", "ok": True}


def test_stalled_is_empty_first_search_without_connection_at_any_level():
    assert team_eval.stalled([EMPTY])
    assert not team_eval.stalled([EMPTY, MCP])
    assert not team_eval.stalled([{**EMPTY, "empty": False}])
    assert not team_eval.stalled([MCP, EMPTY])                          # ilk adım arama değil
    assert not team_eval.stalled([])
    assert team_eval.stalled([_step("soru", "legal", [EMPTY])])         # alt asistan düzeyinde
    assert not team_eval.stalled([_step("soru", "legal", [EMPTY, MCP])])
    assert team_eval.stalled([MCP, _step("soru", "it", [_step("soru", "legal", [EMPTY])])])


def test_search_trail_names_steps_by_depth_without_content():
    steps = [EMPTY, _step("gizli soru S-11873", "legal", [EMPTY, MCP])]
    trail = team_eval.search_trail(steps)
    assert trail == ["search_documents(boş)", "assistant:legal", "legal › search_documents(boş)",
                     "legal › mcp:legal/contract_search"]
    assert "S-11873" not in " ".join(trail)


def _row(**kw) -> dict:
    return {"id": "y02", "kind": "yonlendirme", "passed": False, "missing_facts": [], "fabricated": [],
            "team_problems": [], "forbidden": [], "missing_tools": [], "missing_args": [], "order_ok": True,
            "error": None, "subruns": 0, "subrun_ms": [], "tokens": 0, "seconds": 1.0, "peak": {}, "assistants": [],
            "tools": [], "answer": "", "search_trail": ["search_documents(boş)"], "stalled": True,
            "not_found": "no_sources", **kw}


def test_report_sections_by_mode_side_by_side_in_one_file(tmp_path):
    team_eval.write_team_report(tmp_path, [_row(stalled=False, not_found=None)], "m", 1, 60.0, "single")
    out = team_eval.write_team_report(tmp_path, [_row(), _row(error="model_error")], "m", 1, 60.0, "single",
                                      RetrievalMode.ALWAYS)
    text = out.read_text(encoding="utf-8")
    assert "<!-- yol: single -->" in text and "<!-- yol: single_always -->" in text
    assert "## Yol: single · arama kipi: auto" in text and "## Yol: single · arama kipi: always" in text
    always = text.split("<!-- yol: single_always -->")[1]
    assert "Arama kipi: `always`." in always
    assert "bağlantısız biten koşu: 1/1 (100%)" in always and "hatalı 1" in always
    assert "search_documents(boş)" in always
    team_eval.write_team_report(tmp_path, [_row(stalled=False)], "m", 1, 60.0, "single")      # auto yenilenir
    assert "<!-- yol: single_always -->" in out.read_text(encoding="utf-8")


Y02 = next(s for s in TEAM["scenarios"] if s["id"] == "y02")


async def test_always_single_y02_stalls_on_empty_prefetch():
    """Hatanın imzası uçtan uca: always kipinde y02'nin ön araması boş, sahte model araç çağırmadan metin yazar →
    `stalled`, kökte "bulunamadı" (ürün çıktısı `metadata.not_found`). Gerçek `AgentRunner`, dışarı istek yok."""
    def text_only(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=_reply(content="Sözleşme 31.03.2027'de bitiyor."))
    counter = team_eval.inflight(TEAM, "single", httpx.MockTransport(text_only))
    async with httpx.AsyncClient(base_url="http://litellm.test", transport=counter) as http:
        row = await team_eval.team_scenario(http, SimpleNamespace(key="k", model="m"), Y02, TEAM, counter,
                                            context=32768, limits=EVALS.parent / "infra" / "limits.toml",
                                            score=lambda check, calls, answer: BASE, leaked=lambda answer: False,
                                            preview=300, mode=RetrievalMode.ALWAYS)
    assert row["error"] is None and row["mode"] == "always" and row["tools"] == []
    assert row["search_trail"][0] == "search_documents(boş)" and row["stalled"] and row["not_found"], row


async def test_team_library_still_has_no_documents():
    """GNS adım 2: tek koleksiyonlu sahte kitaplık derlemi gösterir; çok koleksiyonlu olan (bu ölçüm) eski davranışta
    kalır: koleksiyon ve ad görünür, liste boş, okuma yok."""
    import uuid

    import engine_bench

    own = uuid.uuid4()
    library = team_bench.TeamLibrary({own: "İK"})
    assert await library.visible_collections(None, (), None) == (own,)
    assert await library.collection_names(None, (own,)) == ("İK",)
    assert await library.list_documents(None, (own,)) == []
    document = engine_bench.document_id("izin-yonetmeligi.md")
    assert await library.read_document(None, (own,), (), document, None, None) is None
