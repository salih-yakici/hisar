"""DZ3 C8: sırlar kasa okuyucu yan konteynerin tmpfs dosyasından (`<AD>_FILE`); dosya yoksa açılış hatası (konteyner
yeniden başlar, sır boş geçmez); `_FILE` yoksa ortam değişkeni (yerel test)."""
import pytest

from agent.config import secret


def test_secret_comes_from_file_when_file_variable_is_set(tmp_path, monkeypatch):
    (tmp_path / "PORTAL_TOKEN_VOICE_AGENT").write_text("kasadan\n")
    monkeypatch.setenv("PORTAL_TOKEN_VOICE_AGENT_FILE", str(tmp_path / "PORTAL_TOKEN_VOICE_AGENT"))
    monkeypatch.setenv("PORTAL_TOKEN_VOICE_AGENT", "ortamdan")
    assert secret("PORTAL_TOKEN_VOICE_AGENT") == "kasadan"


def test_missing_secret_file_stops_startup(tmp_path, monkeypatch):
    monkeypatch.setenv("REDIS_URL_FILE", str(tmp_path / "REDIS_URL"))
    with pytest.raises(FileNotFoundError):
        secret("REDIS_URL", "redis://localhost:6379/0")


def test_without_file_variable_environment_or_default(monkeypatch):
    monkeypatch.delenv("REDIS_URL_FILE", raising=False)
    monkeypatch.delenv("REDIS_URL", raising=False)
    assert secret("REDIS_URL", "redis://localhost:6379/0") == "redis://localhost:6379/0"


def test_speaker_settings_defaults():
    """KV: model imajdaki CAM++ dosyası, süreçte iki eşzamanlı iz hesabı (compose geçirir)."""
    from agent.config import Settings
    s = Settings()
    assert s.speaker_model == "/app/models/3dspeaker_speech_campplus_sv_en_voxceleb_16k.onnx"
    assert s.speaker_workers == 2
