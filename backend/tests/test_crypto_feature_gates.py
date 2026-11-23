"""Şifreleme isteyen özellikler eski SecretBox anahtarının varlığına değil şifreleme hizmetine bakar (SG F1.7): kasa
varken anahtar olmadan açılır (eski kopyalar kasadan kalktı), kasasız kurulumda anahtarla açılır, ikisi de yoksa
kapalıdır."""
from types import SimpleNamespace

import pytest

from apps.voice_service import dependencies as voice
from hisar_core import config
from hisar_core.crypto import LocalCrypto, TransitCrypto, VaultRequiredError, make_crypto

LOCAL_KEY = "k" * 32


@pytest.fixture
def vault(monkeypatch):
    monkeypatch.setattr(config, "vault_secrets", lambda: object())     # kasa yapılandırılmış (ağa gidilmez)


@pytest.fixture
def no_vault(monkeypatch):
    monkeypatch.setattr(config, "vault_secrets", lambda: None)


def test_vault_without_legacy_key_uses_transit(vault):
    assert isinstance(make_crypto("runs-key", None), TransitCrypto)


def test_without_vault_legacy_key_still_works(no_vault):
    assert isinstance(make_crypto("runs-key", LOCAL_KEY), LocalCrypto)


def test_without_vault_or_key_feature_is_off(no_vault):
    assert make_crypto("runs-key", None) is None


@pytest.mark.parametrize("env", ["prod", "staging", ""])
def test_production_without_vault_does_not_start(no_vault, monkeypatch, env):
    """ANAYASA §7.16, DZ3 A5: gevşek olmayan ortamda kasasız yerel şifreleme yok, anahtar verilse de; süreç açılmaz."""
    monkeypatch.setattr(config, "get_settings", lambda: SimpleNamespace(hisar_env=env))
    for local_key in (LOCAL_KEY, None):
        with pytest.raises(VaultRequiredError):
            make_crypto("api-secrets", local_key)


@pytest.mark.parametrize("env", ["local", "test"])
def test_relaxed_envs_keep_local_crypto(no_vault, monkeypatch, env):
    monkeypatch.setattr(config, "get_settings", lambda: SimpleNamespace(hisar_env=env))
    assert isinstance(make_crypto("api-secrets", LOCAL_KEY), LocalCrypto)


def test_production_with_vault_uses_transit(vault, monkeypatch):
    monkeypatch.setattr(config, "get_settings", lambda: SimpleNamespace(hisar_env="prod"))
    assert isinstance(make_crypto("api-secrets", None), TransitCrypto)


def test_relaxed_envs_match_check_env():
    """Ölçüt tek: `make check-env` (infra/env_secrets.py) ile süreçlerin açılış denetimi aynı ortamları gevşek sayar."""
    from tests.test_env_secrets import env_secrets
    assert config.RELAXED_ENVS == env_secrets.RELAXED_ENVS


@pytest.fixture
def dbos(monkeypatch):
    monkeypatch.setattr(voice.durable, "make_client", lambda **kw: SimpleNamespace(destroy=lambda: None))


def test_call_analysis_opens_with_vault_and_no_legacy_key(vault, dbos):
    _, closers = voice.build_calls(SimpleNamespace(voice_batch_key_secret=None), None, None)
    assert len(closers) == 1                       # analiz açık: çağrı anahtarı şifreli kuyruğa


def test_call_analysis_off_without_vault_or_key(no_vault, dbos):
    _, closers = voice.build_calls(SimpleNamespace(voice_batch_key_secret=None), None, None)
    assert closers == []


def test_batches_off_without_vault_or_key(no_vault):
    service, _ = voice.build_batches(SimpleNamespace(voice_batch_key_secret=None, voice_files_secret="s"), None, None)
    assert service is None
