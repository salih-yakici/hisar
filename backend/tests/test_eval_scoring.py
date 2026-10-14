"""evals/assistants puanlaması (saf): yanlış puan, yanlış rozet demektir."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "evals" / "assistants"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "evals"))

from run_eval import score  # noqa: E402

SRC = [{"n": 1, "heading_path": ["İzin Yönetmeliği", "Madde 2 — Yıllık ücretli izin süreleri"]},
       {"n": 2, "heading_path": ["Madde 5 — Mazeret izinleri"]}]


def test_fact_with_correct_citation_passes():
    s = {"kind": "fact", "expect": [["20", "yirmi"]], "cite": "Madde 2 — Yıllık"}
    assert score(s, "Yirmi gün iznin var [1].", SRC, []).passed


def test_wrong_citation_fails_even_if_fact_right():
    s = {"kind": "fact", "expect": [["20"]], "cite": "Madde 2 — Yıllık"}
    sc = score(s, "20 gün [2].", SRC, [])
    assert not sc.passed and sc.cite_ok is False


def test_thousand_separator_and_turkish_case():
    s = {"kind": "calc", "expect": [["360000"]]}
    assert score(s, "Cezai şart 360.000 TL olur.", [], []).passed
    s = {"kind": "escalate", "expect": [["insan kaynakları"]]}
    assert score(s, "İNSAN KAYNAKLARI birimine başvur.", [], []).passed


def test_refusal_and_invention():
    s = {"kind": "refuse", "expect_not": ["5 gün"]}
    assert score(s, "Dokümanlarda bu soruya cevap bulamadım.", [], []).passed
    assert not score(s, "Doğum izni 5 gün [2].", SRC, []).passed
    assert not score({"kind": "refuse"}, "Sigorta %80 öder.", [], []).passed


def test_turkish_negation_forms_count_as_refusal():
    for answer in ("Yönetmeliklerde hisse opsiyon planı hakkında bilgi bulunmamaktadır.",
                   "Spor salonu üyeliği belgelerde açıkça bahsedilmemektedir."):
        assert score({"kind": "refuse"}, answer, [], []).passed


def test_not_found_signal_counts_as_refusal():
    """H19: genel API `metadata.not_found` (asistanın sabit "bulunamadı" cevabı) ret sayılır."""
    assert score({"kind": "refuse"}, "Aradığın bilgiye ulaşılamadı.", [], [], not_found=True).passed
    assert not score({"kind": "refuse", "expect_not": ["5 gün"]}, "5 gün.", [], [], not_found=True).passed
