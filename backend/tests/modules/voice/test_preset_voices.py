"""Hazır sesler (SES S4, TL 2026-11-09): katalog sesinin örnek kaydı ve tınısı; örnek ilk kullanımda modelin ses
kayıt defterine yüklenir (kurum sesleriyle aynı yol), kayıt defteri olmayan kurulumda listelenmez ve seslendirilmez;
örneksiz ses (modelin kendi sesi) her yerde çalışır."""
import pytest

from hisar_core.errors import AppError
from modules.inference.domain.catalog import parse
from modules.voice.adapters.engines import build_engines
from modules.voice.adapters.yaml_voices import load_voices
from modules.voice.contract import SpeechRequest, Voice
from modules.voice.domain.voices import CatalogVoice, VoiceCatalogError, parse_voices
from modules.voice.services.speakers import SpeakerSync
from modules.voice.services.speech_service import SpeechService
from tests.contracts.inference.fakes import FakeAudioGateway, FakeSpeakerRegistry
from tests.contracts.voice.fakes import FakeObjects, FakeSynthesisLog, FakeWatermarker
from tests.modules.voice.test_library_use import IVR, RAW, Limits
from tests.modules.voice.test_speech_api import VOICES

ELIF = {"id": "elif", "name": "Elif", "description": "Sıcak, sakin", "tags": ["cagri_merkezi"], "language": "tr",
        "family": "voxcpm", "engine_voice": "hp-elif", "gender": "kadin", "sample": "samples/elif.wav"}


def test_catalog_reads_gender_and_sample():
    [v] = parse_voices([("elif.yaml", ELIF)])
    assert (v.voice.gender, v.sample, v.engine_voice, v.sample_audio) == ("kadin", "samples/elif.wav", "hp-elif", None)


@pytest.mark.parametrize(("change", "message"), [
    ({"gender": "kiz"}, "gender"),
    ({"sample": "../gizli.wav"}, "sample"),
    ({"sample": "samples/elif.mp3"}, "sample"),
    ({"engine_voice": "hvabc"}, "hv"),                     # kurum seslerinin önekiyle çakışmaz
])
def test_catalog_rejects_bad_preset_fields(change, message):
    with pytest.raises(VoiceCatalogError, match=message):
        parse_voices([("elif.yaml", {**ELIF, **change})])


def test_loader_reads_the_sample_and_requires_the_file(tmp_path):
    import yaml
    (tmp_path / "elif.yaml").write_text(yaml.safe_dump(ELIF), encoding="utf-8")
    with pytest.raises(VoiceCatalogError, match="örnek kayıt yok"):
        load_voices(tmp_path)
    (tmp_path / "samples").mkdir()
    (tmp_path / "samples" / "elif.wav").write_bytes(b"RIFF-elif")
    assert load_voices(tmp_path)[0].sample_audio == b"RIFF-elif"


def _service(registry):
    elif_ = CatalogVoice(Voice("elif", "Elif", "", ("cagri_merkezi",), "tr", gender="kadin"), "voxcpm", "hp-elif",
                         "samples/elif.wav", b"RIFF-elif")
    gateway, objects = FakeAudioGateway(), FakeObjects()
    svc = SpeechService(*build_engines(parse(RAW, "vllm"), gateway), [*VOICES, elif_], Limits(), None, None,
                        SpeakerSync(registry, objects), FakeWatermarker(), FakeSynthesisLog())
    return svc, gateway


async def test_preset_sample_is_uploaded_once_and_synthesized_by_engine_name():
    registry = FakeSpeakerRegistry()
    svc, gateway = _service(registry)
    listed = [(v.id, v.gender) for v in await svc.voices(IVR)]
    assert listed[0] == ("varsayilan", None) and ("elif", "kadin") in listed
    await svc.synthesize(IVR, SpeechRequest("Merhaba", "elif"))
    assert registry.voices == {"hp-elif": b"RIFF-elif"} and gateway.tts[2]["voice"] == "hp-elif"
    registry.voices["hp-elif"] = b"ayni"                      # ikinci istekte yeniden yüklenmez
    await svc.synthesize(IVR, SpeechRequest("Merhaba", "elif"))
    assert registry.voices["hp-elif"] == b"ayni"


async def test_without_registry_sample_presets_are_hidden_and_refused():
    svc, gateway = _service(None)
    assert [v.id for v in await svc.voices(IVR)] == ["varsayilan"]
    with pytest.raises(AppError) as err:
        await svc.synthesize(IVR, SpeechRequest("Merhaba", "elif"))
    assert err.value.code == "speech_unavailable" and not hasattr(gateway, "tts")
    await svc.synthesize(IVR, SpeechRequest("Merhaba"))      # modelin kendi sesi çalışır
    assert gateway.tts[2]["voice"] == "default"


def test_repository_catalog_samples_exist():
    from hisar_core.config import INFRA_DIR
    for v in load_voices(INFRA_DIR.parent / "catalog" / "voices"):
        assert v.sample is None or v.sample_audio, v.voice.id


def test_repository_presets_are_listed_default_first_then_by_name():
    from modules.voice.domain.voices import for_family
    ids = list(for_family(VOICES, "voxcpm"))
    assert ids[0] == "varsayilan" and ids[1:] == sorted(ids[1:])
    genders = {v.voice.id: v.voice.gender for v in VOICES}
    assert genders["emre"] == "erkek" and {genders[i] for i in ("ebru", "zeynep", "duru")} == {"kadin"}
