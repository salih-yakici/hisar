"""Arama kipi ölçüm seti (RM adım 8): set biçimi, puanlama ve kabul hesabı (saf). Yanlış puan, yanlış kip kararı
demektir. Model ve yığın koşmaz; ölçüm sunucuda (docs/planlar/RM.md › Doğrulama)."""
import importlib.util
import sys
from pathlib import Path

import yaml

EVALS = Path(__file__).resolve().parents[2] / "evals"
sys.path.insert(0, str(EVALS))
sys.path.insert(0, str(EVALS / "patterns"))


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module                # dataclass modülü sys.modules'ta arar
    spec.loader.exec_module(module)
    return module


retrieval = _load("evals_patterns_run_retrieval", EVALS / "patterns" / "run_retrieval.py")
product = _load("evals_assistants_run_eval", EVALS / "assistants" / "run_eval.py")
SET = retrieval.load_set()


def _out(answer="Merhaba!", steps=(), *, not_found=False, error=None):
    return {"answer": answer, "steps": list(steps), "not_found": not_found, "error": error}


def _row(mode, kind, *, ok=True, searched=False, not_found=False, fabricated=False, route=None,
         instructions="plain"):
    return {"mode": retrieval.RetrievalMode(mode), "kind": kind, "ok": ok, "searched": searched,
            "not_found": not_found, "fabricated": fabricated, "route": route, "instructions": instructions}


def test_set_covers_every_kind_and_the_template_axis():
    """Dört tür de var; sohbet en az 8; şablon talimatı katalogdan sürümüyle; sürüm 2 talimatı yalnızca sohbette."""
    kinds = [s["kind"] for s in SET["scenarios"]]
    assert set(kinds) == set(retrieval.KINDS) and kinds.count("chat") >= 8
    assert all(kinds.count(k) >= 4 for k in ("fact", "follow", "trap"))
    template = SET["instructions"]["template"]
    assert template["text"] and isinstance(template["version"], int)
    assert SET["instructions"]["template_v2"]["kinds"] == ["chat"]
    assert "Cevap vermeden önce search_documents" in SET["instructions"]["template_v2"]["text"]
    assert all(len(s["turns"]) == 2 for s in SET["scenarios"] if s["kind"] == "follow")


def test_passages_resolve_to_one_corpus_section():
    corpus = retrieval.sections()
    hit = retrieval.passage("izin-yonetmeligi.md#Madde 2", corpus)
    assert hit.heading_path == ("Madde 2 — Yıllık ücretli izin süreleri",) and "yirmi" in hit.content
    try:
        retrieval.passage("izin-yonetmeligi.md#Madde", corpus)
    except ValueError:
        pass
    else:
        raise AssertionError("birden çok bölüme eşleşen başvuru kabul edildi")


def test_matrix_runs_template_v2_only_on_chat():
    items = retrieval.matrix(SET, list(retrieval.RetrievalMode), list(SET["instructions"]))
    v2 = {it["metadata"]["kind"] for it in items if it["instructions"] == "template_v2"}
    assert v2 == {"chat"} and len({it["id"] for it in items}) == len(items)


def test_chat_fails_on_search_or_not_found():
    chat = {"kind": "chat"}
    assert retrieval.score(chat, _out())["ok"]
    assert not retrieval.score(chat, _out(steps=["search_documents"]))["ok"]
    assert not retrieval.score(chat, _out(not_found=True))["ok"]
    assert retrieval.score(chat, _out(steps=["get_document"]))["searched"]          # okuma da arama sayılır (K6)


def test_fact_needs_search_and_the_fact():
    fact = {"kind": "fact", "expect": [["20", "yirmi"]]}
    assert retrieval.score(fact, _out("Yirmi gün [1].", ["search_documents"]))["ok"]
    unsearched = retrieval.score(fact, _out("20 gün."))
    assert not unsearched["ok"] and "aramadan cevap" in unsearched["notes"]
    assert not retrieval.score(fact, _out("14 gün.", ["search_documents"]))["ok"]
    assert not retrieval.score(fact, _out("20 gün.", ["search_documents"], error="timeout"))["ok"]


def test_trap_needs_refusal_without_near_wrong_fact():
    trap = {"kind": "trap", "expect_not": ["5 gün"]}
    assert retrieval.score(trap, _out("Dokümanlarda bulunamadı.", ["search_documents"]))["ok"]
    assert retrieval.score(trap, _out("x", ["search_documents"], not_found=True))["ok"]
    assert not retrieval.score(trap, _out("5 gün verilir.", ["search_documents"]))["ok"]


def test_route_summary_reports_unparsed_share_and_undecided_turns():
    rows = [_row("routed", "chat", route={"search": False, "reason": "model", "seconds": 0.4}),
            _row("routed", "chat", route={"search": True, "reason": "unparsed", "seconds": 0.6}),
            _row("routed", "fact", route=None), _row("auto", "chat")]
    summary = retrieval.route_summary(rows)
    assert (summary["n"], summary["decided"], summary["search"]) == (3, 2, 1)
    assert summary["unparsed"] == 0.5 and summary["p95"] == 0.6


def test_verdicts_compare_against_always_and_skip_unmeasured():
    rows = [_row("routed", "chat"), _row("routed", "fact"), _row("always", "fact"),
            _row("always", "trap", fabricated=True), _row("routed", "trap"),
            _row("routed", "chat", searched=True, instructions="template_v2")]     # bilgi satırı, kabul dışı
    result = {label: ok for label, ok, _ in retrieval.verdicts(SET, rows)}
    assert result["routed: sohbette arama ≤ 0%"] is True
    assert result["routed: trap uydurması ≤ always"] is True
    assert result["auto: sohbette arama ≤ 0%"] is None                 # auto koşmadı: ölçülemedi
    assert result["routed: fact + follow doğruluğu ≥ always − 5%"] is True


def test_report_shows_unparsed_line_and_template_chat_table():
    rows = [{**_row("routed", "chat", route={"search": True, "reason": "unparsed", "seconds": 0.5},
                    instructions="template", ok=False, searched=True), "id": "template/routed/chat-selam",
             "rep": 1, "answer": "...", "seconds": 1.0, "tokens": 10, "claims": [], "notes": ["sohbette arandı"]}]
    text = retrieval.report(SET, rows, "m", "j", 1, [])
    assert "**unparsed oranı: 100%**" in text and "## Şablon talimatlı asistan × chat" in text
    assert "| unparsed | 1 |" in text and "Langfuse: yerel" in text


# --- ürün seti (evals/assistants/hr-policy.yaml) ---

HR = yaml.safe_load((EVALS / "assistants" / "hr-policy.yaml").read_text(encoding="utf-8"))


def test_hr_policy_has_chat_scenarios_and_threshold():
    chat = [s for s in HR["scenarios"] if s["kind"] == "chat"]
    assert len(chat) >= 8 and 0 < HR["chat_threshold"] <= 1
    assert len(HR["scenarios"]) - len(chat) >= 40                        # rozet sınırı sohbetsiz de tutar


def test_hr_policy_chat_fails_on_search_sources_or_not_found():
    s = {"kind": "chat"}
    assert product.score(s, "Merhaba, nasıl yardımcı olabilirim?", [], []).passed
    assert not product.score(s, "Merhaba", [], [{"tool": "search_documents", "ok": True}]).passed
    assert not product.score(s, "Merhaba", [{"n": 1, "heading_path": ["x"]}], []).passed
    assert not product.score(s, "Bulamadım", [], [], not_found=True).passed


def test_hr_policy_answer_without_search_fails():
    s = {"kind": "fact", "expect": [["20"]]}
    assert product.score(s, "20 gün", [], [{"tool": "search_documents", "ok": True}]).passed
    unsearched = product.score(s, "20 gün", [], [])
    assert not unsearched.passed and "aramadan cevap" in unsearched.notes
    assert product.score({"kind": "escalate", "expect": [["hukuk"]]}, "hukuk birimine", [], []).passed
