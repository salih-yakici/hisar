"""Merkezi sözlük (ADR-088 ek): bütün kurumlarda geçerli, kurumun aynı yazılıştaki kaydı ezer, kurum için "kural"
kaynağıyla işaretlenir; kök kaydı çekimli biçimi yakalar; operatör yönetir (doğrulama, çakışma, üst sınır); göçün
ilk içeriği geçerli ve örnek cümleleri doğru okutur."""
import importlib.util
import uuid

import pytest

from hisar_core.config import INFRA_DIR
from hisar_core.errors import AppError
from modules.voice.contract import CENTRAL_DOMAINS, CentralInput, LexiconEntry
from modules.voice.domain.lexicon import CentralTerm, central_clash, clean_central
from modules.voice.domain.normalize import CURRENCIES, normalize
from modules.voice.services.central_lexicon_service import CentralLexiconService
from tests.contracts.inference.fakes import FakeAudioGateway
from tests.contracts.voice.fakes import FakeCentralLexiconStore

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
    assert normalize("POS 15 TL").spoken == "P O S on beş lira"


def test_dotted_abbreviation_keeps_the_sentence_stop_but_not_before_names():
    central = [*CENTRAL, CentralTerm("Dr.", "doktor")]
    assert normalize("elma vb.", central=central).spoken == "elma ve benzeri."
    assert normalize("kalem vb. Sonra Dr. Ayşe geldi", central=central).spoken == \
        "kalem ve benzeri. Sonra doktor Ayşe geldi"
    assert normalize("kalem vb. ürünler", central=central).spoken == "kalem ve benzeri ürünler"


def test_case_sensitive_pair_with_different_letters_is_allowed():
    central = [CentralTerm("Sn.", "sayın"), CentralTerm("sn.", "saniye")]
    assert normalize("Sn. Ali, 30 sn. bekleyin", central=central).spoken == "sayın Ali, otuz saniye bekleyin"
    assert central_clash(CentralInput("sn.", "saniye"), [CentralTerm("Sn.", "sayın")]) is None
    assert central_clash(CentralInput("sn.", "saniye", case_sensitive=False), [CentralTerm("Sn.", "sayın")])
    assert central_clash(CentralInput("SN.", "x"), [CentralTerm("SN.", "sayın")])


def test_clean_central_rules():
    assert clean_central(CentralInput("  Ltd.   Şti. ", " limitet  şirketi ", domain="abbreviation")) == \
        CentralInput("Ltd. Şti.", "limitet şirketi", True, False, "abbreviation")
    for bad in (CentralInput("-x", "y"), CentralInput("x", " "), CentralInput("x", "y", domain="spor")):
        with pytest.raises(AppError) as e:
            clean_central(bad)
        assert e.value.code == "validation_error"


def _migration(name: str):
    path = INFRA_DIR.parent / "backend" / "migrations" / "versions" / name
    spec = importlib.util.spec_from_file_location(name.removesuffix(".py"), path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _seed() -> list[tuple]:
    """0094'ün ilk içeriği, alanı 0108'in çevirisiyle (bugünkü veritabanındaki hâli)."""
    domains = _migration("0108_english_values_widen.py").DOMAINS
    return [(*row[:4], domains[row[4]]) for row in _migration("0094_voice_central_lexicon.py").SEED]


SEED = _seed()
CATALOG = [CentralTerm(t, r, cs, st) for t, r, cs, st, _ in SEED]


def test_seed_is_valid_unique_and_leaves_currencies_to_the_amount_rule():
    assert len(SEED) > 250 and {d for *_, d in SEED} <= set(CENTRAL_DOMAINS)
    seen: list[CentralTerm] = []
    for t, r, cs, st, d in SEED:
        entry = clean_central(CentralInput(t, r, cs, st, d))
        assert entry.term == t and central_clash(entry, seen) is None, t
        seen.append(CentralTerm(t, r, cs, st))
    assert not {t.term.casefold() for t in CATALOG} & {c.casefold() for c in CURRENCIES}
    assert normalize("1.500 TL EFT", central=CATALOG).spoken == "bin beş yüz lira E F T"


@pytest.mark.parametrize("text,spoken", [
    ("Rica ederim, ricanız iletildi.", "ridja ederim, ridjanız iletildi."),
    ("POS, SMS ve BES", "pos, es em es ve bes"),
    ("ÖSYM ve YÖK, KVKK'ya göre", "Ö S Y M ve yök, K V K K'ye göre"),
    ("Atatürk Mah. Cumhuriyet Cad. No. 5", "Atatürk mahallesi Cumhuriyet caddesi numara beş"),
    ("Deniz Ltd. Şti. ve Kara A.Ş. ile", "Deniz limitet şirketi ve Kara anonim şirketi ile"),
    ("5 km, 3 GB", "beş kilometre, üç gigabayt"),
])
def test_seed_samples(text, spoken):
    assert normalize(text, central=CATALOG).spoken == spoken


async def test_service_cleans_rejects_clashes_and_lets_an_entry_keep_its_own_term():
    store = FakeCentralLexiconStore([CentralInput("Sn.", "sayın")])
    svc = CentralLexiconService(store)
    added = await svc.add(CentralInput(" sn. ", "saniye", domain="unit"), "ops:ali")
    assert (added.term, added.updated_by) == ("sn.", "ops:ali")
    with pytest.raises(AppError) as e:
        await svc.add(CentralInput("SN.", "x", case_sensitive=False), "ops:ali")
    assert e.value.code == "central_term_exists"
    updated = await svc.update(added.id, CentralInput("sn.", "saniye", domain="unit", stem=False), "ops:ayse")
    assert updated.updated_by == "ops:ayse"
    await svc.delete(added.id, "ops:ali")
    assert [x[0] for x in store.events] == ["added", "updated", "removed"]
    assert [e.term for e in await svc.list()] == ["Sn."]


async def test_service_refuses_beyond_the_ceiling(monkeypatch):
    from modules.voice.services import central_lexicon_service as mod
    monkeypatch.setattr(mod, "CENTRAL_MAX", 1)
    svc = CentralLexiconService(FakeCentralLexiconStore([CentralInput("POS", "pos")]))
    with pytest.raises(AppError) as e:
        await svc.add(CentralInput("BES", "bes"), "ops:ali")
    assert e.value.code == "lexicon_limit_reached"


async def test_speech_service_applies_central_terms_after_the_tenant_lexicon():
    from modules.inference.domain.catalog import parse
    from modules.voice.adapters.engines import build_engines
    from modules.voice.adapters.yaml_voices import load_voices
    from modules.voice.contract import SpeechRequest
    from modules.voice.services.speech_service import SpeechService
    from tests.contracts.voice.fakes import FakeSynthesisLog, FakeWatermarker
    from tests.modules.voice.test_lexicon_use import KEY, RAW, Limits, Source

    class Central:
        async def terms(self):
            return [CentralTerm("POS", "pos"), CentralTerm("Maxi", "makzi")]
    gateway = FakeAudioGateway()
    svc = SpeechService(*build_engines(parse(RAW, "vllm"), gateway), load_voices(INFRA_DIR.parent / "catalog" / "voices"),
                        Limits(), Source(), watermarker=FakeWatermarker(), syntheses=FakeSynthesisLog(),
                        central=Central())
    await svc.synthesize(KEY, SpeechRequest("Maxi POS"))
    assert gateway.tts[-1]["input"] == "maksi pos"              # kurum kaydı (maksi) merkezi kaydı ezer
    assert [c.source for c in (await svc.normalize(KEY, "Maxi POS")).changes] == ["lexicon", "rule"]
