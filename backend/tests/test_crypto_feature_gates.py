"""Şifreleme isteyen özellikler eski SecretBox anahtarının varlığına değil şifreleme hizmetine bakar (SG F1.7): kasa
varken anahtar olmadan açılır (eski kopyalar kasadan kalktı), kasasız kurulumda anahtarla açılır, ikisi de yoksa
kapalıdır."""
from types import SimpleNamespace

import pytest

from apps.voice_service import dependencies as voice
from hisar_core import config
from hisar_core.crypto import LocalCrypto, TransitCrypto, make_crypto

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


@pytest.fixture
def dbos(monkeypatch):
    monkeypatch.setattr(voice.durable, "make_client", lambda: SimpleNamespace(destroy=lambda: None))


def test_call_analysis_opens_with_vault_and_no_legacy_key(vault, dbos):
    _, closers = voice.build_calls(SimpleNamespace(voice_batch_key_secret=None), None, None)
    assert len(closers) == 1                       # analiz açık: çağrı anahtarı şifreli kuyruğa


def test_call_analysis_off_without_vault_or_key(no_vault, dbos):
    _, closers = voice.build_calls(SimpleNamespace(voice_batch_key_secret=None), None, None)
    assert closers == []


def test_batches_off_without_vault_or_key(no_vault):
    service, _ = voice.build_batches(SimpleNamespace(voice_batch_key_secret=None, voice_files_secret="s"), None, None)
    assert service is None
