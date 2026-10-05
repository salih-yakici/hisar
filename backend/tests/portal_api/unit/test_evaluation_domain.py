"""Değerlendirme kuralları (ADR-024): doğrulama, kesin kontroller, geçme, yargıç cevabı okuma, içe aktarma."""
import io

import pytest

from hisar_core.errors import AppError
from portal_api.adapters.eval_import import SpreadsheetCaseImporter
from portal_api.domain.evaluation import (EvalCase, Verdict, checks, clean_cases, judge_prompt, parse_judgement,
                                          passed)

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
    assert passed(Verdict.CORRECT, ok, False) and not passed(Verdict.PARTIAL, ok, False)
    wrong_cite = checks(case, "Yıllık izin 14 gündür [2].", SOURCES)          # atıf başka dokümana
    assert wrong_cite.source_ok is False and not passed(Verdict.CORRECT, wrong_cite, False)
    missing = checks(case, "Yıllık izin iki haftadır [1].", SOURCES)
    assert missing.must_include_ok is False and "eksik ifade: 14" in missing.notes[0]
    assert checks(EvalCase("Q", "x", ("360000",)), "Tutar 360.000 TL.", []).must_include_ok   # binlik ayırıcı


def test_refuse_cases():
    case = EvalCase("Doğum izni kaç hafta?", refuse=True)
    good = checks(case, "Bu bilgi dokümanlarda bulunamadı.", [])
    assert good.refuse_ok and passed(Verdict.CORRECT, good, True)
    bad = checks(case, "Doğum izni 16 haftadır.", [])
    assert bad.refuse_ok is False and not passed(Verdict.CORRECT, bad, True)
    assert "uydurmamalı" in judge_prompt(case, "x")
    no_collections = "Erişebildiğim bir doküman koleksiyonu yok, bu yüzden cevap veremiyorum."   # agent sabit cevabı
    assert checks(case, no_collections, []).refuse_ok


@pytest.mark.parametrize(("raw", "expected"), [
    ('{"karar": "dogru", "gerekce": "Tamam."}', (Verdict.CORRECT, "Tamam.")),
    ('Değerlendirme:\n```json\n{"karar": "Kısmen", "gerekce": "Süre eksik."}\n```', (Verdict.PARTIAL, "Süre eksik.")),
    ('{"karar": "yanlış"}', (Verdict.INCORRECT, "")),
    ("Doğru bence.", None),
    ('{"karar": "belki"}', None),
])
def test_parse_judgement(raw, expected):
    assert parse_judgement(raw) == expected


def test_import_csv_and_xlsx():
    csv = ("Soru;Beklenen cevap;Olmazsa olmaz;Kaynak;Cevabı yok;Etiket\n"
           "Yıllık izin kaç gün?;14 gün;14;izin.pdf;;izin\n"
           "Doğum izni?;;;;evet;\n").encode("utf-8-sig")
    cases = SpreadsheetCaseImporter().parse("set.csv", csv)
    assert cases[0] == EvalCase("Yıllık izin kaç gün?", "14 gün", ("14",), "izin.pdf", False, "izin")
    assert cases[1].refuse and cases[1].expected == ""

    from openpyxl import Workbook
    wb = Workbook()
    wb.active.append(["question", "expected answer", "must include"])
    wb.active.append(["Kıdem tazminatı?", "Yıl başına 30 gün", "30 gün; yıl"])
    buf = io.BytesIO()
    wb.save(buf)
    cases = SpreadsheetCaseImporter().parse("Set.XLSX", buf.getvalue())
    assert cases == [EvalCase("Kıdem tazminatı?", "Yıl başına 30 gün", ("30 gün", "yıl"))]

    for name, data, code in [("x.pdf", b"%PDF", "unsupported_eval_file"), ("x.xlsx", b"bozuk", "unsupported_eval_file"),
                             ("x.csv", b"baslik;yok\n1;2\n", "validation_error")]:
        with pytest.raises(AppError) as e:
            SpreadsheetCaseImporter().parse(name, data)
        assert e.value.code == code
