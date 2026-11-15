"""Merkezi sözlük (ADR-088 ek): bütün kurumlarda geçerli, kurumun aynı yazılıştaki kaydı ezer, kurum için "kural"
kaynağıyla işaretlenir; kök kaydı çekimli biçimi yakalar; dosya bozuksa süreç açılmaz."""
import uuid

import pytest

from modules.voice.adapters.yaml_lexicon import load_central
from modules.voice.contract import LexiconEntry
from modules.voice.domain.lexicon import CentralLexiconError, CentralTerm, parse_central
from modules.voice.domain.normalize import normalize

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
        "Deniz limitet şirketi ve Kara limitet"


def test_without_central_terms_behaviour_is_unchanged():
    assert normalize("POS 15 TL").spoken == "pe o se on beş lira"


def test_parse_rejects_duplicates_bad_terms_and_unknown_fields():
    ok = {"entries": [{"term": "SMS", "reading": "es em es"}, {"term": "rica", "reading": "ricâ", "stem": True,
                                                               "case_sensitive": False}]}
    assert parse_central([("a.yaml", ok)]) == [CentralTerm("SMS", "es em es"),
                                               CentralTerm("rica", "ricâ", False, True)]
    with pytest.raises(CentralLexiconError, match="zaten var"):
        parse_central([("a.yaml", ok), ("b.yaml", {"entries": [{"term": "sms", "reading": "x"}]})])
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
