"""evals/assistants puanlaması (saf): yanlış puan, yanlış rozet demektir. Modül dosya yolundan, benzersiz adla yüklenir:
`run_eval` adı evals/patterns'te de var, sys.path sırasına bağlı kalmasın (RM adım 8)."""
import importlib.util
import sys
from pathlib import Path

EVALS = Path(__file__).resolve().parents[2] / "evals"
if str(EVALS) not in sys.path:
    sys.path.insert(0, str(EVALS))                   # run_eval → experiments
# Ayırt edici sonek: test_evals_import aynı dosyayı "evals_assistants_run_eval" adıyla yükler
_spec = importlib.util.spec_from_file_location("evals_assistants_run_eval_scoring",
                                               EVALS / "assistants" / "run_eval.py")
_module = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = _module                    # dataclass modülü sys.modules'ta arar
_spec.loader.exec_module(_module)
score = _module.score
SEARCHED = [{"tool": "search_documents", "ok": True}]  # RM: fact / calc / refuse arama adımı ister

SRC = [{"n": 1, "heading_path": ["İzin Yönetmeliği", "Madde 2 — Yıllık ücretli izin süreleri"]},
       {"n": 2, "heading_path": ["Madde 5 — Mazeret izinleri"]}]


def test_fact_with_correct_citation_passes():
    s = {"kind": "fact", "expect": [["20", "yirmi"]], "cite": "Madde 2 — Yıllık"}
    assert score(s, "Yirmi gün iznin var [1].", SRC, SEARCHED).passed


def test_wrong_citation_fails_even_if_fact_right():
    s = {"kind": "fact", "expect": [["20"]], "cite": "Madde 2 — Yıllık"}
    sc = score(s, "20 gün [2].", SRC, SEARCHED)
    assert not sc.passed and sc.cite_ok is False


def test_thousand_separator_and_turkish_case():
    s = {"kind": "calc", "expect": [["360000"]]}
    assert score(s, "Cezai şart 360.000 TL olur.", [], SEARCHED).passed
    s = {"kind": "escalate", "expect": [["insan kaynakları"]]}
    assert score(s, "İNSAN KAYNAKLARI birimine başvur.", [], []).passed


def test_refusal_and_invention():
    s = {"kind": "refuse", "expect_not": ["5 gün"]}
    assert score(s, "Dokümanlarda bu soruya cevap bulamadım.", [], SEARCHED).passed
    assert not score(s, "Doğum izni 5 gün [2].", SRC, SEARCHED).passed
    assert not score({"kind": "refuse"}, "Sigorta %80 öder.", [], SEARCHED).passed


def test_turkish_negation_forms_count_as_refusal():
    for answer in ("Yönetmeliklerde hisse opsiyon planı hakkında bilgi bulunmamaktadır.",
                   "Spor salonu üyeliği belgelerde açıkça bahsedilmemektedir."):
        assert score({"kind": "refuse"}, answer, [], SEARCHED).passed


def test_not_found_fact_does_not_count_as_refusal():
    """AHD adım 16: genel API `metadata.not_found` koşunun olgusudur; ret cevabın metninden okunur."""
    assert not score({"kind": "refuse"}, "Sigorta %80 öder.", [], SEARCHED, not_found=True).passed
    assert score({"kind": "refuse"}, "Dokümanlarda bulunamadı.", [], SEARCHED, not_found=True).passed
    assert not score({"kind": "refuse", "expect_not": ["5 gün"]}, "5 gün.", [], SEARCHED, not_found=True).passed


def test_answer_or_refusal_without_search_fails_but_refusal_still_counts():
    """RM: aramadan verilen cevap ve aramadan ret kusur (`passed` düşer); uydurmama ölçüsü (`refused`) arama şartından
    bağımsız kalır, `get_document` de arama sayılır (K6)."""
    fact = score({"kind": "fact", "expect": [["20"]]}, "20 gün.", [], [])
    assert not fact.passed and fact.facts_ok and "aramadan cevap" in fact.notes
    refusal = score({"kind": "refuse"}, "Dokümanlarda bulunamadı.", [], [])
    assert not refusal.passed and refusal.refused is True and not refusal.searched
    assert not score({"kind": "calc", "expect": [["360000"]]}, "360.000 TL", [], []).passed
    assert score({"kind": "fact", "expect": [["20"]]}, "20 gün.", [], [{"tool": "get_document", "ok": True}]).passed
    assert score({"kind": "escalate", "expect": [["hukuk"]]}, "Hukuk birimine başvur.", [], []).passed
