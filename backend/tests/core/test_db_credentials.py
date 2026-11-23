"""SR: servisin kalıcı veritabanı kullanıcısının parolası kasanın sabit rolünden; döndürme zamanına kadar önbellekte,
sonra yeniden okunur; bağlantı kurulamazsa (`OperationalError`) parola yeniden okunur, yalnızca değiştiyse bir kez daha
denenir ve uyarı loglanır; kasa yokken eldeki parola.
Yalnızca uygulama adresi (DATABASE_URL) kasadaki parolayla açılır, hisar_ops ve göç adresi statik kalır."""
import logging
from types import SimpleNamespace

import psycopg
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


def _listener(monkeypatch, creds, vault, error=psycopg.OperationalError):
    """`do_connect` dinleyicisi; sahte sürücü kasadaki güncel parolayla açılır, eskisini `error` ile reddeder."""
    monkeypatch.setattr(creds, "start", lambda: None)
    engine = create_engine("sqlite://")
    seen = []

    def connect(*args, **kwargs):
        seen.append(kwargs["password"])
        if kwargs["password"] != vault.password:
            raise error("password authentication failed")
        return "conn"
    monkeypatch.setattr(engine.dialect, "connect", connect)
    core_db._use_credentials(engine, creds)
    [listener] = list(engine.dialect.dispatch.do_connect)       # SQLAlchemy dönen bağlantıyı kullanır
    creds.current()
    return (lambda: listener(engine.dialect, None, [], {})), seen


def test_rotated_password_is_retried_once_and_logged(monkeypatch, caplog):
    """Döndürme anında eski parolayla açılan bağlantı reddedilir: parola değiştiyse bir kez daha denenir, uyarı
    loglanır (yalnızca servis adı)."""
    vault, _, creds = _creds()
    connect, seen = _listener(monkeypatch, creds, vault)
    vault.password = "p2"
    with caplog.at_level(logging.WARNING, logger="hisar.db"):
        assert connect() == "conn"
    assert seen == ["p1", "p2"]
    [record] = [r for r in caplog.records if r.name == "hisar.db"]
    assert record.levelno == logging.WARNING and record.getMessage() == "db.connect_retried_rotated_password"
    assert record.service == "rag-service" and "p1" not in str(record.__dict__) and "p2" not in str(record.__dict__)


def test_unchanged_password_raises_the_connection_error_as_is(monkeypatch, caplog):
    vault, _, creds = _creds()
    connect, seen = _listener(monkeypatch, creds, vault)
    vault.password = "p2"                                       # sunucu reddediyor, kasa ise hâlâ p1 veriyor
    monkeypatch.setattr(vault, "get_static_credentials",
                        lambda name, mount_point: {"data": {"username": "hisar_svc_rag_service", "password": "p1",
                                                            "ttl": 3600}})
    with pytest.raises(psycopg.OperationalError), caplog.at_level(logging.WARNING, logger="hisar.db"):
        connect()
    assert seen == ["p1"] and not [r for r in caplog.records if r.name == "hisar.db"]


def test_other_errors_are_not_retried(monkeypatch):
    vault, _, creds = _creds()
    connect, seen = _listener(monkeypatch, creds, vault, error=RuntimeError)
    vault.password = "p2"                                       # parola değişmiş olsa da yalnızca bağlantı hatası
    rereads = []
    monkeypatch.setattr(creds, "reread", lambda: rereads.append(1) or True)
    with pytest.raises(RuntimeError):
        connect()
    assert seen == ["p1"] and rereads == []


def test_only_the_app_url_uses_vault_credentials(monkeypatch):
    creds = object()
    monkeypatch.setattr(core_db, "db_credentials", lambda: creds)
    monkeypatch.setattr(core_db, "get_settings",
                        lambda: SimpleNamespace(database_url="postgresql+psycopg://postgres:5432/hisar"))
    assert core_db._rotating_credentials("postgresql+psycopg://postgres:5432/hisar") is creds
    assert core_db._rotating_credentials("postgresql+psycopg://hisar_ops:x@postgres:5432/hisar") is None
    assert core_db.make_sync_engine("postgresql+psycopg://hisar_ops:x@postgres:5432/hisar") is None
