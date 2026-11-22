"""DZ3 C8: kasa okuyucu yan konteyner servisin sırlarını tmpfs'e alan başına dosya olarak yazar; `ready` işareti
bütün alanlardan sonra; değişen alan yeniden yazılır, kaldırılan alanın dosyası silinir; kasa ulaşılamazsa eldeki
dosyalar kalır; ilk okuma başarısızsa süreç açılmaz (konteyner yeniden başlar)."""
import stat

import pytest

from hisar_core import vault_files
from hisar_core.vault import VaultError


class FakeSecrets:
    def __init__(self, *rounds):
        self.rounds = list(rounds)

    def service_secrets(self):
        got = self.rounds.pop(0)
        if isinstance(got, Exception):
            raise got
        return got


class StopLoopError(Exception):
    pass


def _sleeper(turns):
    def sleep(seconds):
        assert seconds == vault_files.REFRESH_S
        if not turns:
            raise StopLoopError
        turns.pop()
    return sleep


def test_fields_become_owner_only_files_and_ready_comes_last(tmp_path):
    changed = vault_files.write_files({"A_TOKEN": "bir", "REDIS_URL": "redis://u:p@r/0"}, tmp_path)
    assert changed == ["A_TOKEN", "REDIS_URL"]
    assert (tmp_path / "A_TOKEN").read_text() == "bir" and (tmp_path / vault_files.READY).is_file()
    assert stat.S_IMODE((tmp_path / "A_TOKEN").stat().st_mode) == vault_files.FILE_MODE
    assert sorted(p.name for p in tmp_path.iterdir()) == ["A_TOKEN", "REDIS_URL", "ready"]   # geçici dosya kalmaz


def test_only_changed_fields_are_rewritten_and_removed_fields_deleted(tmp_path):
    vault_files.write_files({"A_TOKEN": "bir", "B_TOKEN": "iki"}, tmp_path)
    assert vault_files.write_files({"A_TOKEN": "bir", "B_TOKEN": "iki"}, tmp_path) == []
    assert vault_files.write_files({"A_TOKEN": "yeni"}, tmp_path) == ["A_TOKEN", "B_TOKEN"]
    assert (tmp_path / "A_TOKEN").read_text() == "yeni" and not (tmp_path / "B_TOKEN").exists()


def test_field_name_must_be_an_environment_name(tmp_path):
    with pytest.raises(VaultError, match="dosya adı olamaz"):
        vault_files.write_files({"../x": "v"}, tmp_path)
    assert list(tmp_path.iterdir()) == []


def test_serve_rereads_and_keeps_files_when_vault_is_unreachable(tmp_path):
    secrets = FakeSecrets({"A_TOKEN": "bir"}, VaultError("kasaya ulaşılamadı"), {"A_TOKEN": "iki"})
    with pytest.raises(StopLoopError):
        vault_files.serve(secrets, tmp_path, sleep=_sleeper([1, 1]))
    assert (tmp_path / "A_TOKEN").read_text() == "iki" and secrets.rounds == []


def test_first_read_failure_stops_the_process(tmp_path):
    with pytest.raises(VaultError):
        vault_files.serve(FakeSecrets(VaultError("giriş reddedildi")), tmp_path, sleep=_sleeper([]))
    assert not (tmp_path / vault_files.READY).exists()


def test_main_requires_vault_configuration(tmp_path, monkeypatch):
    for name in ("BAO_ADDR", "BAO_APPROLE_FILE", "BAO_SERVICE"):
        monkeypatch.delenv(name, raising=False)
    with pytest.raises(SystemExit, match="kasa yapılandırması yok"):
        vault_files.main([str(tmp_path)])
