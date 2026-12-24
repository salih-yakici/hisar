"""ingest-worker bağlaması (GR adım 8): saklama işi resim nesnelerini siler, süpürme zamanlanmış işi conversations
kovasında `ingest` (süpürme) kullanıcısıyla koşar, kova kapanışta kapanır. Mantık conversations modülünde
(`tests/modules/conversations/test_image_sweep.py`); burada yalnızca neyin neye bağlandığı."""
import types
import typing

import pytest

from apps.ingest_worker.config import IngestSettings
from apps.ingest_worker.dependencies import Wired, wire
from apps.shared.wiring.tenants import PgTenantPresence
from modules.conversations.adapters.pg_retention import PgConversationRetentionScope
from modules.conversations.adapters.s3_images import S3ImageStore
from modules.conversations.services.image_sweep import ImageSweep
from modules.conversations.services.retention import ConversationRetention
from modules.platform.adapters.pg_directory import PgTenantIds


@pytest.fixture
async def wired():
    w = wire(IngestSettings(system_ingest_key="test-key", documents_store_secret="test-secret"))
    yield w
    w.jobs.destroy()
    await w.http.aclose()
    await w.engine.dispose()


def _job(wired: Wired, name: str):
    return {s.name: s for s in wired.schedules}[name]


def _owner(wired: Wired, name: str) -> typing.Any:
    """Zamanlanmış işin `run`'ı bağlı yöntemdir; sahibi iş nesnesi."""
    return typing.cast(types.MethodType, _job(wired, name).run).__self__


def test_image_sweep_runs_hourly_on_conversations_bucket_with_sweep_user(wired):
    sweep = _owner(wired, "conversations.sweep_images")
    assert isinstance(sweep, ImageSweep) and _job(wired, "conversations.sweep_images").cron == "50 * * * *"
    assert isinstance(sweep._store, S3ImageStore)
    bucket = sweep._store._b
    assert bucket.bucket == "conversations" and bucket._cfg.access_key == "ingest"
    assert isinstance(sweep._presence, PgTenantPresence)          # K9: kurum kaydı durumdan bağımsız
    assert isinstance(sweep._dir, PgTenantIds) and isinstance(sweep._scope, PgConversationRetentionScope)


def test_retention_deletes_images_with_the_same_store_and_bucket_closes(wired):
    retention, sweep = _owner(wired, "conversations.retention"), _owner(wired, "conversations.sweep_images")
    assert isinstance(retention, ConversationRetention) and isinstance(sweep, ImageSweep)
    assert retention._images is sweep._store                     # saklama işi resmi siler, yetimi süpürücü toplar
    assert retention._scope is sweep._scope
    assert any(b is sweep._store._b for b in wired.buckets)       # main.cleanup kapatır


def test_schedule_names_are_unique_and_jobs_return_only_a_count(wired):
    """DBOS'a yalnızca sayı yazılır (`hisar_core.jobs.Schedule`); ad iş akışının kayıtlı adıdır, tekil."""
    names = [s.name for s in wired.schedules]
    assert len(names) == len(set(names))
    for schedule in wired.schedules:
        assert typing.get_type_hints(schedule.run).get("return") is int, schedule.name
