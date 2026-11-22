"""SR: servisin kalıcı veritabanı kullanıcısının parolası kasanın sabit rolünden; döndürme zamanına kadar önbellekte,
sonra yeniden okunur; yeni bağlantı reddedilirse parola yeniden okunup bir kez daha denenir; kasa yokken eldeki parola.
Yalnızca uygulama adresi (DATABASE_URL) kasadaki parolayla açılır, hisar_ops ve göç adresi statik kalır."""
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine

from hisar_core import db as core_db
from hisar_core.vault import DbCredentials, VaultError


class FakeVault:
    def __init__(self):
        self.reads, self.password, self.ttl, self.down = 0, "p1", 3600, False
        self.secrets = SimpleNamespace(database=self)

    def get_static_credentials(self, name, mount_point):
        assert (name, mount_point) == ("rag-service", "database")
        if self.down:
            raise ConnectionError("kasa yok")
        self.reads += 1
        return {"data": {"username": "hisar_svc_rag_service", "password": self.password, "ttl": self.ttl}}


class Secrets:
    def __init__(self, vault):
        self._vault = vault

    def client(self):
        return self._vault


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def _creds():
    vault, clock = FakeVault(), Clock()
    return vault, clock, DbCredentials(Secrets(vault), "rag-service", clock=clock)


def test_password_is_cached_until_the_next_rotation():
    vault, clock, creds = _creds()
    assert creds.current() == ("hisar_svc_rag_service", "p1") and creds.current()[1] == "p1"
    assert vault.reads == 1
    vault.password, clock.now = "p2", clock.now + 3599          # döndürme öncesi: önbellek
    assert creds.current()[1] == "p1" and vault.reads == 1
    clock.now += 1                                              # döndürme zamanı geldi: yeniden okunur
    assert creds.current()[1] == "p2" and vault.reads == 2
    assert creds.wait_s() == 3600 + DbCredentials.MIN_WAIT_S   # arka plan: döndürmeden hemen sonra


def test_read_at_rotation_instant_retries_shortly():
    vault, clock, creds = _creds()
    vault.ttl = 0                                               # kasa henüz döndürmedi
    creds.current()
    assert creds.wait_s() == 2 * DbCredentials.MIN_WAIT_S


def test_reread_reports_only_a_changed_password():
    vault, _, creds = _creds()
    creds.current()
    assert creds.reread() is False                              # parola aynı: bağlantı hatası başka nedenden
    vault.password = "p2"
    assert creds.reread() is True and creds.current()[1] == "p2"


def test_vault_outage_keeps_the_known_password():
    vault, clock, creds = _creds()
    creds.current()
    vault.down, clock.now = True, clock.now + 7200
    assert creds.current()[1] == "p1" and creds.reread() is False


def test_first_read_failure_is_a_vault_error_without_values():
    class Denied(FakeVault):
        def get_static_credentials(self, name, mount_point):
            from hvac import exceptions
            raise exceptions.Forbidden("permission denied")
    with pytest.raises(VaultError, match="rag-service"):
        DbCredentials(Secrets(Denied()), "rag-service").current()


def test_rejected_connection_retries_once_with_the_rotated_password(monkeypatch):
    """Döndürme anında eski parolayla açılan bağlantı reddedilir: parola yeniden okunur, bir kez daha denenir."""
    vault, _, creds = _creds()
    monkeypatch.setattr(creds, "start", lambda: None)
    engine = create_engine("sqlite://")
    seen = []

    def connect(*args, **kwargs):
        seen.append(kwargs["password"])
        if kwargs["password"] != vault.password:
            raise RuntimeError("password authentication failed")
        return "conn"
    monkeypatch.setattr(engine.dialect, "connect", connect)
    core_db._use_credentials(engine, creds)
    [listener] = list(engine.dialect.dispatch.do_connect)       # SQLAlchemy dönen bağlantıyı kullanır
    creds.current()
    vault.password = "p2"
    assert listener(engine.dialect, None, [], {}) == "conn"
    assert seen == ["p1", "p2"]
    seen.clear()
    with pytest.raises(RuntimeError):                           # parola değişmediyse yeniden denenmez
        vault.password = "p3"
        monkeypatch.setattr(creds, "reread", lambda: False)
        listener(engine.dialect, None, [], {})
    assert seen == ["p2"]


def test_only_the_app_url_uses_vault_credentials(monkeypatch):
    creds = object()
    monkeypatch.setattr(core_db, "db_credentials", lambda: creds)
    monkeypatch.setattr(core_db, "get_settings",
                        lambda: SimpleNamespace(database_url="postgresql+psycopg://postgres:5432/hisar"))
    assert core_db._dynamic("postgresql+psycopg://postgres:5432/hisar") is creds
    assert core_db._dynamic("postgresql+psycopg://hisar_ops:x@postgres:5432/hisar") is None
    assert core_db.make_sync_engine("postgresql+psycopg://hisar_ops:x@postgres:5432/hisar") is None
