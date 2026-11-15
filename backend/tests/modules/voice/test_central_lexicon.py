"""Merkezi sözlük (ADR-088 ek): bütün kurumlarda geçerli, kurumun aynı yazılıştaki kaydı ezer, kurum için "kural"
kaynağıyla işaretlenir; kök kaydı çekimli biçimi yakalar; dosya bozuksa süreç açılmaz."""
import uuid

import pytest

from hisar_core.config import INFRA_DIR
from modules.voice.adapters.yaml_lexicon import load_central
from modules.voice.contract import LexiconEntry
from modules.voice.domain.lexicon import CentralLexiconError, CentralTerm, parse_central
from modules.voice.domain.normalize import CURRENCIES, normalize

CENTRAL = [CentralTerm("POS", "pos"), CentralTerm("vb.", "ve benzeri"), CentralTerm("Ltd. Şti.", "limitet şirketi"),
           CentralTerm("Ltd.", "limitet"), CentralTerm("rica", "ricâ", case_sensitive=False, stem=True),
           CentralTerm("BES", "bes")]


def _own(term, reading, exact=False):
    return LexiconEntry(uuid.uuid4(), "tts", term, reading, exact)


def test_central_terms_apply_before_rules_and_are_marked_as_rule():
    r = normalize("POS cihazı, kalem vb. için 3 adet.", central=CENTRAL)
    assert r.spoken == "pos cihazı, kalem ve benzeri için üç adet."
    assert [(c.original, c.source) for c in r.changes] == [("POS", "rule"), ("vb.", "rule"), ("3", "rule")]


def test_tenant_entry_overrides_the_central_one_regardless_of_case():
    r = normalize("POS ve BES", [_own("pos", "pi o es")], CENTRAL)
    assert r.spoken == "pi o es ve bes"
    assert [c.source for c in r.changes] == ["lexicon", "rule"]


def test_case_sensitive_central_term_leaves_ordinary_words_alone():
    assert normalize("bes ve Pos", central=CENTRAL).spoken == "bes ve Pos"


def test_stem_catches_inflected_forms_and_suffix_after_apostrophe():
    r = normalize("Rica ederim, ricası var; ricamızı ilettik. Rica'ya", central=CENTRAL)
    assert r.spoken == "ricâ ederim, ricâsı var; ricâmızı ilettik. ricâya"


def test_longest_term_wins():
    assert normalize("Deniz Ltd. Şti. ve Kara Ltd.", central=CENTRAL).spoken == \
        "Deniz limitet şirketi ve Kara limitet."


def test_without_central_terms_behaviour_is_unchanged():
    assert normalize("POS 15 TL").spoken == "pe o se on beş lira"


def test_parse_rejects_duplicates_bad_terms_and_unknown_fields():
    ok = {"entries": [{"term": "SMS", "reading": "es em es"}, {"term": "rica", "reading": "ricâ", "stem": True,
                                                               "case_sensitive": False}]}
    assert parse_central([("a.yaml", ok)]) == [CentralTerm("SMS", "es em es"),
                                               CentralTerm("rica", "ricâ", False, True)]
    with pytest.raises(CentralLexiconError, match="zaten var"):
        parse_central([("a.yaml", ok), ("b.yaml", {"entries": [{"term": "SMS", "reading": "x"}]})])
    for bad in ({"entries": [{"term": "-x", "reading": "x"}]}, {"entries": [{"term": "x", "reading": ""}]},
                {"entries": [{"term": "x", "reading": "y", "note": "z"}]}, {"entries": [{"term": "x",
                                                                                    "reading": "y", "stem": "evet"}]},
                {"terms": []}, None):
        with pytest.raises(CentralLexiconError):
            parse_central([("a.yaml", bad)])


def test_loader_reads_every_file_and_missing_folder_is_empty(tmp_path):
    assert load_central(tmp_path / "yok") == []
    (tmp_path / "a.yaml").write_text("entries:\n  - {term: POS, reading: pos}\n", encoding="utf-8")
    (tmp_path / "b.yaml").write_text("entries:\n  - {term: SMS, reading: es em es}\n", encoding="utf-8")
    assert [t.term for t in load_central(tmp_path)] == ["POS", "SMS"]


def test_dotted_abbreviation_keeps_the_sentence_stop_but_not_before_names():
    central = [*CENTRAL, CentralTerm("Dr.", "doktor")]
    assert normalize("elma vb.", central=central).spoken == "elma ve benzeri."
    assert normalize("kalem vb. Sonra Dr. Ayşe geldi", central=central).spoken == \
        "kalem ve benzeri. Sonra doktor Ayşe geldi"
    assert normalize("kalem vb. ürünler", central=central).spoken == "kalem ve benzeri ürünler"


def test_case_sensitive_pair_with_different_letters_is_allowed():
    pair = {"entries": [{"term": "Sn.", "reading": "sayın"}, {"term": "sn.", "reading": "saniye"}]}
    central = parse_central([("a.yaml", pair)])
    assert normalize("Sn. Ali, 30 sn. bekleyin", central=central).spoken == "sayın Ali, otuz saniye bekleyin"
    with pytest.raises(CentralLexiconError):
        parse_central([("a.yaml", {"entries": [{"term": "Sn.", "reading": "sayın"},
                                               {"term": "sn.", "reading": "saniye", "case_sensitive": False}]})])


CATALOG = load_central(INFRA_DIR.parent / "catalog" / "voices" / "lexicon")


def test_catalog_loads_and_leaves_currencies_to_the_amount_rule():
    assert len(CATALOG) > 250
    assert not {t.term.casefold() for t in CATALOG} & {c.casefold() for c in CURRENCIES}
    assert normalize("1.500 TL EFT", central=CATALOG).spoken == "bin beş yüz lira e fe te"


@pytest.mark.parametrize("text,spoken", [
    ("Rica ederim, ricanız iletildi.", "ricâ ederim, ricânız iletildi."),
    ("POS, SMS ve BES", "pos, es em es ve bes"),
    ("ÖSYM ve YÖK, KVKK'ya göre", "ö se ye me ve yök, ke ve ke keye göre"),
    ("Atatürk Mah. Cumhuriyet Cad. No. 5", "Atatürk mahallesi Cumhuriyet caddesi numara beş"),
    ("Deniz Ltd. Şti. ve Kara A.Ş. ile", "Deniz limitet şirketi ve Kara anonim şirketi ile"),
    ("5 km, 3 GB", "beş kilometre, üç gigabayt"),
])
def test_catalog_samples(text, spoken):
    assert normalize(text, central=CATALOG).spoken == spoken
