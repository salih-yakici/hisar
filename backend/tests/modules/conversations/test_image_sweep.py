"""Sohbet resmi süpürücüsü (GR K6, K8, K9; security koşul 6, teslim notu 6) — sahte portlarla, kırmızı örnekler:
dizin okunamaz ya da boşsa toptan silme yok (log + sayaç); dizindeki (askıdaki dahil) kurum kalır; kaydı durumundan
bağımsız duran kurum kalır; önekte genç nesne varsa kalır; UUID olmayan öneke dokunulmaz; saklama + 1 günden eski ve
1 günden eski yetim silinir, daha genci kalır. Saklama işi silinen satırların resimlerini işlem sonrası siler."""
import logging
import uuid
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta

from prometheus_client import REGISTRY

from hisar_core.limits import Limit
from modules.conversations.contract import image_key
from modules.conversations.services.image_sweep import ImageSweep
from modules.conversations.services.retention import ConversationRetention
from tests.contracts.conversations.fakes import FakeImageStore

NOW = datetime(2026, 12, 20, 12, tzinfo=UTC)
RETENTION_DAYS = 90


class Directory:
    def __init__(self, ids=None, *, fail=False):
        self.ids, self.fail = ids or [], fail

    async def tenant_ids(self):
        if self.fail:
            raise RuntimeError("dizin okunamadı")
        return list(self.ids)


class Presence:
    def __init__(self, alive=()):
        self.alive, self.asked = set(alive), []

    async def exists(self, tenant_id):
        self.asked.append(tenant_id)
        return tenant_id in self.alive


class Limits:
    async def effective(self, tenant_id):
        return {Limit.CONVERSATION_RETENTION_DAYS: RETENTION_DAYS}


class Rows:
    """Kurumun resim satırları (RetentionScope: `image_keys`)."""

    def __init__(self, keys):
        self.keys = keys

    def scope(self):
        @asynccontextmanager
        async def scope(tenant_id):
            yield self
        return scope

    async def image_keys(self):
        return set(self.keys)


def _put(store, tenant, age: timedelta, subject="kc-ali"):
    key = image_key(tenant, subject, uuid.uuid4())
    store.objects_by_key[key] = (b"webp", NOW - age)
    return key


def _sweep(store, directory, rows=None, presence=None):
    return ImageSweep(directory, presence or Presence(), store, (rows or Rows(set())).scope(), Limits(),
                      clock=lambda: NOW)


def _skipped(reason):
    return REGISTRY.get_sample_value("hisar_image_sweep_skipped_total", {"reason": reason}) or 0


async def test_unreadable_or_empty_directory_deletes_nothing(caplog):
    store, gone = FakeImageStore(), uuid.uuid4()
    old = _put(store, gone, timedelta(days=400))
    for directory, reason in ((Directory(fail=True), "unreadable"), (Directory([]), "empty")):
        before = _skipped(reason)
        with caplog.at_level(logging.WARNING, logger="hisar.conversations"):
            assert await _sweep(store, directory).run() == 0
        assert old in store.objects_by_key
        assert _skipped(reason) == before + 1
        assert any(r.message == "conversations.image_sweep_skipped" for r in caplog.records)


async def test_gone_tenant_prefix_is_deleted_only_when_safe():
    store, known = FakeImageStore(), uuid.uuid4()
    gone, alive, young = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    gone_keys = [_put(store, gone, timedelta(days=3)), _put(store, gone, timedelta(days=2), "kc-veli")]
    alive_key = _put(store, alive, timedelta(days=30))                 # dizinde yok ama kaydı duruyor (ör. bekleyen)
    young_keys = [_put(store, young, timedelta(days=30)), _put(store, young, timedelta(hours=2))]
    odd = "images/yedek/eski.webp"
    store.objects_by_key[odd] = (b"x", NOW - timedelta(days=400))      # UUID olmayan önek
    known_key = _put(store, known, timedelta(days=3))
    presence = Presence(alive={alive})
    deleted = await _sweep(store, Directory([known]), Rows({known_key}), presence).run()
    assert deleted == len(gone_keys)
    assert not any(k in store.objects_by_key for k in gone_keys)
    assert {alive_key, *young_keys, odd, known_key} <= set(store.objects_by_key)
    assert set(presence.asked) == {gone, alive}                        # genç önekte kayda bile sorulmaz


async def test_suspended_tenant_in_directory_keeps_its_prefix():
    """Dizin (`tenant_ids()`: active, provisioning, suspended) kurumu biliyorsa toptan silme yok; yalnızca yaş ve
    yetim."""
    store, suspended = FakeImageStore(), uuid.uuid4()
    kept = _put(store, suspended, timedelta(days=30))
    presence = Presence()
    assert await _sweep(store, Directory([suspended]), Rows({kept}), presence).run() == 0
    assert kept in store.objects_by_key and presence.asked == []


async def test_age_and_orphans_within_a_tenant():
    store, tenant = FakeImageStore(), uuid.uuid4()
    expired = _put(store, tenant, timedelta(days=RETENTION_DAYS + 1, minutes=1))
    within = _put(store, tenant, timedelta(days=RETENTION_DAYS, hours=23))
    orphan = _put(store, tenant, timedelta(days=1, minutes=1))
    fresh_orphan = _put(store, tenant, timedelta(hours=20))           # yükleme satırını henüz yazmamış olabilir
    rows = Rows({expired, within})
    assert await _sweep(store, Directory([tenant]), rows).run() == len([expired, orphan])
    assert set(store.objects_by_key) == {within, fresh_orphan}


async def test_store_failure_is_logged_and_nothing_deleted(caplog):
    store, tenant = FakeImageStore(), uuid.uuid4()
    _put(store, tenant, timedelta(days=400))
    store.fail = True
    with caplog.at_level(logging.WARNING, logger="hisar.conversations"):
        assert await _sweep(store, Directory([tenant])).run() == 0
    assert any(r.message == "conversations.image_sweep_failed" for r in caplog.records)


async def test_retention_releases_images_of_purged_rows_after_commit():
    tenant = uuid.uuid4()
    store = FakeImageStore()
    gone = _put(store, tenant, timedelta(days=100))
    kept = _put(store, tenant, timedelta(days=1))

    class Retention:
        async def purge_conversations(self, older_than):
            return 1

        async def purge_pending_attachments(self, older_than):
            return 0

        async def clear_expired_raw(self):
            return 0

        def released_images(self):
            return [gone]

    class Directory1:
        async def tenant_ids(self):
            return [tenant]

    @asynccontextmanager
    async def scope(tenant_id):
        yield Retention()

    class RetentionLimits:
        async def effective(self, tenant_id):
            return {Limit.CONVERSATION_RETENTION_DAYS: RETENTION_DAYS}

    assert await ConversationRetention(Directory1(), scope, RetentionLimits(), store).run() == 1
    assert set(store.objects_by_key) == {kept}
    store.fail = True                                                  # depo yanıt vermez: iş bozulmaz, loglanır
    assert await ConversationRetention(Directory1(), scope, RetentionLimits(), store).run() == 1
