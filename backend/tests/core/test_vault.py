"""SG F1 (ADR-091): servis sırlarını kendi AppRole kimliğiyle kasadan okur; ayarlar kasadan dolar, ortam önceliklidir
(yerel test, CI); kasa yapılandırılmamışsa davranış aynı; yarım yapılandırma ve ulaşılamayan kasa servisi açmaz;
belirteç bitmeden yeniden girilir; politika dışı yol okunmaz."""
import json

import pytest
from hvac import exceptions as hvac_errors

from hisar_core import config as core_config
from hisar_core.vault import OpenBaoSecrets, VaultConfig, VaultError

SECRETS = {"LITELLM_MASTER_KEY": "sk-kasadan", "DATABASE_URL": "postgresql+psycopg://u:p@db/hisar"}


class FakeClient:
    logins = 0

    def __init__(self, url, timeout):
        self.url, self.auth, self.secrets = url, self, self
        self.approle, self.kv, self.v2 = self, self, self

    def login(self, role_id, secret_id):
        assert (role_id, secret_id) == ("rol", "gizli")
        FakeClient.logins += 1
        return {"auth": {"client_token": "t", "lease_duration": 3600}}

    def read_secret_version(self, path, mount_point, raise_on_deleted_version):
        if path != "portal-api":
            raise hvac_errors.Forbidden("permission denied")
        assert mount_point == "hisar"
        return {"data": {"data": SECRETS}}


@pytest.fixture
def approle(tmp_path):
    f = tmp_path / "approle"
    f.write_text(json.dumps({"role_id": "rol", "secret_id": "gizli"}))
    return f


def test_config_is_off_without_env_and_rejects_half_config(approle):
    assert VaultConfig.from_env({}) is None
    with pytest.raises(VaultError, match="BAO_SERVICE"):
        VaultConfig.from_env({"BAO_ADDR": "http://openbao:8200", "BAO_APPROLE_FILE": str(approle)})
    cfg = VaultConfig.from_env({"BAO_ADDR": "http://openbao:8200", "BAO_APPROLE_FILE": str(approle),
                                "BAO_SERVICE": "portal-api"})
    assert (cfg.service, cfg.mount) == ("portal-api", "hisar")


def test_reads_own_secret_and_relogs_before_token_expiry(approle):
    now = [0.0]
    FakeClient.logins = 0
    secrets = OpenBaoSecrets(VaultConfig("http://openbao:8200", approle, "portal-api"), FakeClient, lambda: now[0])
    assert secrets.service_secrets() == SECRETS and FakeClient.logins == 1
    now[0] = 3000.0
    secrets.service_secrets()
    assert FakeClient.logins == 1                                      # süre yeterli: aynı belirteç
    now[0] = 3400.0
    secrets.service_secrets()
    assert FakeClient.logins == 2                                      # bitişe 5 dk kala yeniden giriş
    with pytest.raises(VaultError, match="kapalı: rag-service"):
        secrets.read("rag-service")                                    # başka servisin yolu


def test_unreadable_identity_or_unreachable_vault_fails_closed(tmp_path, approle):
    with pytest.raises(VaultError, match="kimlik dosyası"):
        OpenBaoSecrets(VaultConfig("http://openbao:8200", tmp_path / "yok", "portal-api"), FakeClient).read("x")

    class Down(FakeClient):
        def login(self, role_id, secret_id):
            raise ConnectionError("yok")
    with pytest.raises(VaultError, match="ulaşılamadı"):
        OpenBaoSecrets(VaultConfig("http://openbao:8200", approle, "portal-api"), Down).read("portal-api")


def test_settings_fill_from_vault_and_env_wins(monkeypatch):
    from apps.portal_api.config import OpsSettings      # ana anahtar portal-api'de yok, ops'ta (F1.8)

    monkeypatch.setattr(core_config, "vault_values", lambda: SECRETS)
    monkeypatch.delenv("LITELLM_MASTER_KEY", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    s = OpsSettings(_env_file=None)
    assert s.litellm_master_key == "sk-kasadan" and s.database_url == SECRETS["DATABASE_URL"]
    monkeypatch.setenv("LITELLM_MASTER_KEY", "sk-ortam")
    assert OpsSettings(_env_file=None).litellm_master_key == "sk-ortam"


def test_settings_unchanged_when_vault_is_not_configured(monkeypatch):
    for k in ("BAO_ADDR", "BAO_APPROLE_FILE", "BAO_SERVICE"):
        monkeypatch.delenv(k, raising=False)
    core_config.vault_values.cache_clear()
    try:
        assert core_config.vault_values() == {}
    finally:
        core_config.vault_values.cache_clear()
