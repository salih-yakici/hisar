"""Portal açılışında hazır ses bilgisi (GSS Y9, teslim notu h): seslendirme rolünün ailesi ve kayıt defteri kurulumun
yapılandırmasından bir kez; ses kataloğu bozuksa (görüşme sesi yok ya da örneksiz, ikinci örneksiz hazır ses) süreç
açılmaz. Bağlama `apps.shared.wiring.transaction.tenant_scope` (`state.voice_presets`); Postgres'te
`tests/contracts/studio/test_settings.py::test_general_voice_checked_kept_cleared_and_audited` koşar."""
import shutil

import pytest

from apps.portal_api.config import get_portal_settings
from apps.portal_api.main import voice_presets
from modules.voice.contract import CALL_VOICE, DEFAULT_VOICE
from modules.voice.domain.voices import VoiceCatalogError


def test_server_install_reads_the_catalog_with_the_tts_family_and_registry():
    presets = voice_presets(get_portal_settings().model_copy(update={"model_backend": "vllm"}))
    assert presets.ready and CALL_VOICE in presets.sampled and presets.sampleless == {DEFAULT_VOICE}


def test_install_without_a_tts_role_cannot_speak_but_still_resolves_the_sampleless_voice():
    presets = voice_presets(get_portal_settings().model_copy(update={"model_backend": "ollama"}))
    assert not presets.ready and DEFAULT_VOICE in presets.sampleless


@pytest.mark.parametrize("drop", ["duru.yaml", "samples"])
def test_broken_voice_catalog_stops_the_server_install(tmp_path, drop):
    settings = get_portal_settings()
    shutil.copytree(settings.catalog_dir / "voices", tmp_path / "voices")
    target = tmp_path / "voices" / drop
    if target.is_dir():                                   # örnekler yok: görüşme sesi örneksiz okunamaz
        shutil.rmtree(target)
        for f in (tmp_path / "voices").glob("*.yaml"):
            f.write_text("\n".join(x for x in f.read_text(encoding="utf-8").splitlines()
                                   if not x.startswith("sample:")), encoding="utf-8")
    else:
        target.unlink()
    with pytest.raises(VoiceCatalogError):
        voice_presets(settings.model_copy(update={"model_backend": "vllm", "catalog_dir": tmp_path}))
