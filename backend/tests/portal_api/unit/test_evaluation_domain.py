"""Değerlendirme kuralları (ADR-024): doğrulama, kesin kontroller, geçme, yargıç cevabı okuma, içe aktarma."""
import io
from uuid import uuid4

import pytest

from hisar_core.documents.archive import ArchiveBounds
from hisar_core.errors import AppError
from portal_api.adapters.eval_import import SpreadsheetCaseImporter
from portal_api.domain.evaluation import (
    EvalCase,
    Passage,
    Verdict,
    checks,
    clean_cases,
    judge_prompt,
    parse_judgement,
    parse_suggestions,
    passed,
    spread,
    suggest_prompt,
)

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
[{"pasaj": 1, "soru": "Evlenince  kaç gün izin var?", "cevap": "Üç gün.", "ifadeler": ["üç gün", "beş gün", "ücretli izin"]},
 {"pasaj": 2, "soru": "Mevcut soru?", "cevap": "x", "ifadeler": []},
 {"pasaj": 9, "soru": "Yok pasaj?", "cevap": "x"},
 {"pasaj": 0, "soru": "Sıfırıncı pasaj?", "cevap": "x"},
 {"pasaj": 2, "soru": "", "cevap": "x"},
 {"pasaj": 2, "soru": "Mesai ücreti?", "cevap": "", "ifadeler": []}]"""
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
