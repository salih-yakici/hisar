"""SG F1.6: geçici veritabanı kullanıcısı kasadan; kira yenilenir, en çok süreye yaklaşınca yeni kullanıcı alınır;
yalnızca uygulama adresi (DATABASE_URL) geçici kullanıcıyla açılır, hisar_ops ve göç adresi statik kalır."""
from types import SimpleNamespace

import pytest

from hisar_core import db as core_db
from hisar_core.vault import DbCredentials, VaultError


class FakeVault:
    def __init__(self, renew_to=3600):
        self.issued, self.renew_to = 0, renew_to
        self.secrets = SimpleNamespace(database=self)
        self.sys = self

    def generate_credentials(self, name, mount_point):
        assert (name, mount_point) == ("rag-service", "database")
        self.issued += 1
        return {"lease_id": f"l{self.issued}", "lease_duration": 3600,
                "data": {"username": f"v-rag-{self.issued}", "password": f"p{self.issued}"}}

    def renew_lease(self, lease_id, increment):
        if self.renew_to is None:
            raise RuntimeError("kira yok")
        return {"lease_duration": self.renew_to}


class Secrets:
    def __init__(self, vault):
        self._vault = vault

    def client(self):
        return self._vault


def test_issues_once_and_recycles_at_half_lease():
    vault = FakeVault()
    creds = DbCredentials(Secrets(vault), "rag-service")
    assert creds.current() == ("v-rag-1", "p1") and creds.current() == ("v-rag-1", "p1")
    assert vault.issued == 1 and creds.recycle_s == 1800


def test_renewal_keeps_user_until_max_ttl_then_issues_new():
    vault = FakeVault()
    creds = DbCredentials(Secrets(vault), "rag-service")
    creds.current()
    assert creds.refresh() == 1200 and creds.current()[0] == "v-rag-1"     # tam süre yenilendi
    vault.renew_to = 1500                                                   # en çok süreye yaklaştı
    creds.refresh()
    assert creds.current()[0] == "v-rag-2"
    vault.renew_to = None                                                   # kira kayboldu
    creds.refresh()
    assert creds.current()[0] == "v-rag-3"


def test_issue_failure_is_a_vault_error_without_values():
    class Denied(FakeVault):
        def generate_credentials(self, name, mount_point):
            from hvac import exceptions
            raise exceptions.Forbidden("permission denied")
    with pytest.raises(VaultError, match="rag-service"):
        DbCredentials(Secrets(Denied()), "rag-service").current()


def test_only_the_app_url_uses_dynamic_credentials(monkeypatch):
    creds = object()
    monkeypatch.setattr(core_db, "db_credentials", lambda: creds)
    monkeypatch.setattr(core_db, "get_settings",
                        lambda: SimpleNamespace(database_url="postgresql+psycopg://postgres:5432/hisar"))
    assert core_db._dynamic("postgresql+psycopg://postgres:5432/hisar") is creds
    assert core_db._dynamic("postgresql+psycopg://hisar_ops:x@postgres:5432/hisar") is None
    assert core_db.make_sync_engine("postgresql+psycopg://hisar_ops:x@postgres:5432/hisar") is None
