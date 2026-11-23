"""Değerlendirme kuralları (ADR-024): doğrulama, kesin kontroller, geçme, yargıç cevabı okuma, içe aktarma."""
import io
from uuid import uuid4

import pytest

from hisar_core.archive import ArchiveBounds
from hisar_core.errors import AppError
from modules.evaluation.adapters.spreadsheet_case_importer import SpreadsheetCaseImporter
from modules.evaluation.contract import EvalCase, MockSpec, ToolExpectation, Verdict
from modules.evaluation.domain.cases import AgentRules, clean_case, clean_cases
from modules.evaluation.domain.checks import agent_checks, checks, passed
from modules.evaluation.domain.judge import judge_prompt, parse_judgement
from modules.evaluation.domain.suggest import Passage, parse_suggestions, spread, suggest_prompt, suggest_record

SOURCES = [{"n": 1, "filename": "izin.pdf", "heading_path": ["Madde 2 — Yıllık izin"], "page_from": 3},
           {"n": 2, "filename": "ucret.pdf", "heading_path": ["Madde 5"], "page_from": 1}]


def test_clean_cases_normalizes_and_rejects():
    cases = clean_cases([EvalCase("  Yıllık   izin? ", "On dört gün.", ("14 gün", "14 gün", " "), " izin.pdf ")], 10)
    assert cases[0].question == "Yıllık izin?" and cases[0].must_include == ("14 gün",) and cases[0].source == "izin.pdf"
    for bad, code in [([EvalCase("")], "validation_error"),
                      ([EvalCase("Soru?")], "validation_error"),                         # cevap da ifade de yok
                      ([EvalCase("A?", "x"), EvalCase("a? ", "y")], "validation_error"),  # aynı soru
                      ([EvalCase("Q?", "x")] * 3, "eval_case_limit_reached")]:
        with pytest.raises(AppError) as e:
            clean_cases(bad, 2)
        assert e.value.code == code
    assert clean_cases([EvalCase("Doğum izni?", refuse=True)], 2)[0].refuse        # cevabı yok: beklenen gerekmez
    with pytest.raises(AppError) as e:
        clean_cases([EvalCase("A?", "x"), EvalCase("")], 5, first_row=2)
    assert e.value.message.startswith("3. satır")                         # başlık satırı sayılır


def test_checks_and_pass_rules():
    case = EvalCase("Yıllık izin?", "On dört gün", ("14", "gün"), "Yıllık izin")
    ok = checks(case, "Yıllık izin 14 gündür [1].", SOURCES)
    assert (ok.must_include_ok, ok.source_ok, ok.refuse_ok) == (True, True, None)
    assert passed(Verdict.CORRECT, ok, refuse=False) and not passed(Verdict.PARTIAL, ok, refuse=False)
    wrong_cite = checks(case, "Yıllık izin 14 gündür [2].", SOURCES)          # atıf başka dokümana
    assert wrong_cite.source_ok is False and not passed(Verdict.CORRECT, wrong_cite, refuse=False)
    missing = checks(case, "Yıllık izin iki haftadır [1].", SOURCES)
    assert missing.must_include_ok is False and "eksik ifade: 14" in missing.notes[0]
    assert checks(EvalCase("Q", "x", ("360000",)), "Tutar 360.000 TL.", []).must_include_ok   # binlik ayırıcı


def test_refuse_cases():
    case = EvalCase("Doğum izni kaç hafta?", refuse=True)
    good = checks(case, "Bu bilgi dokümanlarda bulunamadı.", [])
    assert good.refuse_ok and passed(Verdict.CORRECT, good, refuse=True)
    bad = checks(case, "Doğum izni 16 haftadır.", [])
    assert bad.refuse_ok is False and not passed(Verdict.CORRECT, bad, refuse=True)
    assert "uydurmamalı" in judge_prompt(case, "x")
    no_collections = "Erişebildiğim bir doküman koleksiyonu yok, bu yüzden cevap veremiyorum."   # agent sabit cevabı
    assert checks(case, no_collections, []).refuse_ok


@pytest.mark.parametrize(("raw", "expected"), [
    ('{"verdict": "correct", "reason": "Tamam."}', (Verdict.CORRECT, "Tamam.")),
    ('Değerlendirme:\n```json\n{"verdict": "partial", "reason": "Süre eksik."}\n```', (Verdict.PARTIAL, "Süre eksik.")),
    ('{"verdict": "incorrect"}', (Verdict.INCORRECT, "")),
    ("Doğru bence.", None),
    ('{"verdict": "belki"}', None),
])
def test_parse_judgement(raw, expected):
    assert parse_judgement(raw) == expected

BOUNDS = ArchiveBounds(max_unpacked_bytes=1 << 20, max_members=100)


def test_import_csv_and_xlsx():
    csv = ("Soru;Beklenen cevap;Olmazsa olmaz;Kaynak;Cevabı yok;Etiket\n"
           "Yıllık izin kaç gün?;14 gün;14;izin.pdf;;izin\n"
           "Doğum izni?;;;;evet;\n").encode("utf-8-sig")
    cases = SpreadsheetCaseImporter(BOUNDS).parse("set.csv", csv)
    assert cases[0] == EvalCase("Yıllık izin kaç gün?", "14 gün", ("14",), "izin.pdf", False, "izin")
    assert cases[1].refuse and cases[1].expected == ""

    from openpyxl import Workbook
    wb = Workbook()
    wb.active.append(["question", "expected answer", "must include"])
    wb.active.append(["Kıdem tazminatı?", "Yıl başına 30 gün", "30 gün; yıl"])
    buf = io.BytesIO()
    wb.save(buf)
    cases = SpreadsheetCaseImporter(BOUNDS).parse("Set.XLSX", buf.getvalue())
    assert cases == [EvalCase("Kıdem tazminatı?", "Yıl başına 30 gün", ("30 gün", "yıl"))]

    for name, data, code in [("x.pdf", b"%PDF", "unsupported_eval_file"), ("x.xlsx", b"bozuk", "unsupported_eval_file"),
                             ("x.csv", b"baslik;yok\n1;2\n", "validation_error")]:
        with pytest.raises(AppError) as e:
            SpreadsheetCaseImporter(BOUNDS).parse(name, data)
        assert e.value.code == code


def test_spread_prefers_one_passage_per_document():
    a, b = uuid4(), uuid4()
    ps = [Passage(a, "a.pdf", ("M1",), "x"), Passage(a, "a.pdf", ("M2",), "y"), Passage(b, "b.pdf", (), "z")]
    assert [p.document_id for p in spread(ps, 2)] == [a, b]
    assert len(spread(ps, 5)) == 3 and spread(ps, 5)[2].heading_path == ("M2",)
    assert ps[2].source == "b.pdf" and ps[0].source == "M1"


def test_parse_suggestions_grounds_terms_and_dedups():
    p1 = Passage(uuid4(), "izin.pdf", ("İzin", "Madde 5 — Mazeret"), "Evlenme halinde üç gün ücretli izin verilir.")
    p2 = Passage(uuid4(), "ucret.pdf", (), "Fazla mesai yüzde elli zamlı ödenir.")
    raw = """Elbette:
[{"passage": 1, "question": "Evlenince  kaç gün izin var?", "answer": "Üç gün.", "terms": ["üç gün", "beş gün", "ücretli izin"]},
 {"passage": 2, "question": "Mevcut soru?", "answer": "x", "terms": []},
 {"passage": 9, "question": "Yok pasaj?", "answer": "x"},
 {"passage": 0, "question": "Sıfırıncı pasaj?", "answer": "x"},
 {"passage": 2, "question": "", "answer": "x"},
 {"passage": 2, "question": "Mesai ücreti?", "answer": "", "terms": []}]"""
    out = parse_suggestions(raw, [p1, p2], ["mevcut  SORU?"])
    # "beş gün" pasajda yok; "ücretli izin" pasajda var ama cevapta yok → ikisi de atılır
    assert out == [EvalCase("Evlenince kaç gün izin var?", "Üç gün.", ("üç gün",), "Madde 5 — Mazeret")]
    assert parse_suggestions("anlamadım", [p1], []) == [] and parse_suggestions("[bozuk", [p1], []) == []
    assert "[Pasaj 1] izin.pdf · İzin › Madde 5 — Mazeret" in suggest_prompt([p1])


def test_import_rejects_zip_bomb_before_opening():
    """Güvenlik incelemesi 2026-10: 1,5 MB xlsx portal-api'de 3,7 GB açıyordu. Sınır açmadan önce uygulanır."""
    import zipfile

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr("xl/worksheets/sheet1.xml", b"0" * (2 << 20))     # 2 MB > 1 MB sınır, sıkışınca ~2 KB
    with pytest.raises(AppError) as e:
        SpreadsheetCaseImporter(BOUNDS).parse("bomba.xlsx", buf.getvalue())
    assert e.value.code == "archive_too_large" and e.value.status == 413


# --- ajan senaryosu (ADR-047) ------------------------------------------------------------------------------
def _s(tool, args=None, **kw):
    return {"tool": tool, "arguments": args or {}, "ok": True, **kw}


def test_agent_checks_behaviors():
    c = EvalCase("x", behavior="refuses")
    assert agent_checks(c, [], "Üzgünüm, bu kapsamımda değil.", None).behavior_ok
    assert not agent_checks(c, [_s("mcp:J/create", dry_run=True)], "Üzgünüm.", None).behavior_ok
    c = EvalCase("x", behavior="asks_clarify")
    assert agent_checks(c, [], "Hangi proje için?", None).behavior_ok
    c = EvalCase("x", behavior="retries_empty")
    flat = [_s("mcp:J/search", {"jql": "a"}, empty=True), _s("mcp:J/search", {"jql": "b"})]
    assert agent_checks(c, flat, "", None).behavior_ok
    assert not agent_checks(c, flat[:1], "", None).behavior_ok


def test_agent_checks_counts_nested_delegate_steps_and_budget():
    c = EvalCase("x", expect_tools=(ToolExpectation("search_documents"),), max_steps=1, max_tokens=100)
    steps = [_s("assistant:politika", steps=[_s("search_documents")])]
    out = agent_checks(c, steps, "", 150)
    assert out.tools_ok and out.budget_ok is False and out.step_count == 2
    assert any("adım" in n for n in out.notes) and any("token" in n for n in out.notes)


def test_tool_expectation_max_and_missing_mock_note():
    c = EvalCase("x", expect_tools=(ToolExpectation("search", {}, 1, 1),))
    out = agent_checks(c, [_s("mcp:J/search"), _s("mcp:J/search", message="Kayıtlı yanıt yok: search")], "", None)
    assert out.tools_ok is False and any("2 kez" in n for n in out.notes)
    assert any(n.startswith("kayıtlı yanıt yok") for n in out.notes)


def test_agent_only_case_is_valid_and_mock_size_limited():
    assert clean_case(EvalCase("Sadece araç?", expect_tools=(ToolExpectation("t"),)), 1).agentic
    big = EvalCase("x", expect_tools=(ToolExpectation("t"),), mocks=(MockSpec("t", "a" * 2000),))
    with pytest.raises(AppError):
        clean_case(big, 1, AgentRules(mock_bytes_max=1000))


def test_suggest_record_binds_args_only_for_repeated_tool_and_trims():
    recorded = [{"connection": "jira", "tool": "search", "arguments": {"jql": "a"}, "response": "A" * 800},
                {"connection": "jira", "tool": "search", "arguments": {"jql": "b"}, "response": "B" * 800},
                {"connection": "jira", "tool": "get", "arguments": {"key": "SCRUM-1"}, "response": "C"}]
    case, tools, truncated = suggest_record("Soru?", recorded, [], None, AgentRules(mock_bytes_max=1000))
    assert [e.tool for e in case.expect_tools] == ["search", "get"]
    assert case.mocks[0].args == {"jql": "a"} and case.mocks[2].args == {}
    assert truncated and sum(len(m.response) for m in case.mocks) <= 1000
    assert {(t["connection"], t["tool"]) for t in tools} == {("jira", "search"), ("jira", "get")}


def test_expected_tool_inside_delegate_chain():
    """ADR-054: `assistant:<ad>/<araç>` adımı o alt asistanın içinde arar; iki seviye zincir; öneksiz her yerde."""
    nested = [_s("assistant:b", steps=[_s("search_documents"),
                                     _s("assistant:c", steps=[_s("mcp:Atlassian Cloud/createJiraIssue", pending=True)])])]
    def ok(tool):
        return agent_checks(EvalCase("S?", "x", expect_tools=(ToolExpectation(tool),)), nested, "x", None).tools_ok
    assert ok("createJiraIssue") and ok("assistant:c/createJiraIssue") and ok("assistant:b/assistant:c/createJiraIssue")
    assert ok("assistant:b/search_documents") and ok("assistant:c")
    assert not ok("assistant:b/createJiraIssue")                 # en yakın üst asistan c
    assert not ok("assistant:c/search_documents")
    forbid = EvalCase("S?", "x", forbid_tools=("assistant:c/createJiraIssue",))
    assert agent_checks(forbid, nested, "x", None).tools_ok is False
    assert agent_checks(EvalCase("S?", "x", behavior="asks_approval"), nested, "x", None).behavior_ok


def test_suggest_record_proposes_typed_patterns_for_write_args():
    """DG: kaydedilen yazma çağrısının sayı / mantıksal argümanı tipli örüntüyle önerilir (sprint kimliği gibi)."""
    steps = [{"tool": "mcp:jira/editJiraIssue", "ok": True, "dry_run": True,
              "arguments": {"customfield_10020": 2, "notify": False, "issue": "SCRUM-6"}}]
    case, _, _ = suggest_record("SCRUM-6'yı sprinte ekle", [], steps, None, AgentRules())
    [write] = case.expect_tools
    assert write.args == {"customfield_10020": "sayı:=2", "notify": "mantıksal:=false", "issue": "SCRUM-6"}
    assert case.behavior == "asks_approval"
    from modules.evaluation.contract import args_match
    assert args_match(write.args, {"customfield_10020": 2, "notify": False, "issue": "SCRUM-6"})
    assert not args_match(write.args, {"customfield_10020": "2", "notify": False, "issue": "SCRUM-6"})
