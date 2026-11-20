"""Silinenler süpürmesi (YT3 K12 c): kiracı başına kendi `deleted_retention_days` süresiyle; bir kurumun hatası
diğerlerini durdurmaz."""
import uuid
from contextlib import asynccontextmanager

from hisar_core.limits import Limit
from modules.knowledge.workflows.trash import DeletedDocumentPurge

A, B, C = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()


class _Dir:
    async def tenant_ids(self):
        return [A, B, C]


class _Limits:
    async def get(self, tenant_id, limit):
        assert limit is Limit.DELETED_RETENTION_DAYS
        return {A: 30, B: 7, C: 1}[tenant_id]


async def test_each_tenant_uses_its_own_retention_and_failures_are_isolated():
    calls = []

    class _Jobs:
        def __init__(self, tenant_id):
            self._t = tenant_id

        async def purge_deleted(self, days):
            if self._t == B:
                raise RuntimeError("db")
            calls.append((self._t, days))
            return 2

    @asynccontextmanager
    async def scope(tenant_id):
        yield _Jobs(tenant_id)

    assert await DeletedDocumentPurge(_Dir(), scope, _Limits()).run() == 4
    assert calls == [(A, 30), (C, 1)]
