"""Gerçek doküman yük denemesi (H17 K3): portal-api'nin yükleme servisiyle N doküman → ingest-worker → ready.

Portal-api konteynerinde çalışır (DB, nesne deposu ve iş kuyruğu ortamı oradan; betik imajda yok):

  docker compose exec -T portal-api python - < ../backend/scripts/load_documents.py

İlk etkin kurumda geçici bir koleksiyon açar, dokümanları portal'ın kendi yolundan yükler (nesne → satır + iş aynı
transaction'da), hepsi bitene kadar bekler, sonra koleksiyonu siler. Yükleme hız sınırı bu ölçümde uygulanmaz.
Çıktı: toplam süre, doküman başına hazır olma süresi p50 / p95, başarısız sayısı.
"""
from __future__ import annotations

import asyncio
import io
import json
import os
import time
import uuid
from types import SimpleNamespace
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from apps.portal_api.adapters.studio_collection_usage import StudioCollectionUsage
from apps.portal_api.config import get_portal_settings
from apps.portal_api.dependencies import tenant_scope
from apps.portal_api.wiring.jobs import WORKFLOW_CLASSES
from hisar_core import durable
from hisar_core.config import required
from hisar_core.db import make_engine, tenant_session
from hisar_core.identity import Actor, Principal, Role
from hisar_core.limits import load_defaults
from hisar_core.objectstore import S3Bucket, S3Config
from modules.knowledge.adapters.dbos_ingest_queue import DbosIngestQueue
from modules.knowledge.adapters.s3_raw import S3ObjectStore
from modules.knowledge.services.collection_archive import CollectionArchive
from modules.knowledge.services.collections_service import CollectionsService
from modules.knowledge.services.documents_service import DocumentsService

COUNT = int(os.environ.get("LOAD_DOCUMENTS", "100"))


class _NoLimit:
    async def hit(self, bucket: str, limit: int, window_s: int) -> bool:
        return True

    async def used(self, bucket: str) -> int:
        return 0


def _text(i: int) -> bytes:
    body = "\n\n".join(f"MADDE {m} Konu {i}-{m}\nYük denemesi dokümanı {i}, madde {m}: çalışma saatleri, izin "
                       f"hakları ve bildirim süreleri bu maddede düzenlenir." for m in range(1, 9))
    return body.encode()


async def _active_tenant(sessions: async_sessionmaker[AsyncSession]) -> uuid.UUID:
    async with sessions() as s:
        ids = list((await s.execute(text("SELECT tenant_ids()"))).scalars())
    for t in ids:
        async with tenant_session(sessions, t) as s:
            if (await s.execute(text("SELECT status FROM tenants WHERE id = :t"), {"t": t})).scalar() == "active":
                return t
    raise SystemExit("etkin kurum yok")


async def main() -> dict[str, Any]:
    settings = get_portal_settings()
    engine = make_engine()
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    client = durable.make_client(instances=WORKFLOW_CLASSES)
    bucket = S3Bucket(S3Config(settings.objectstore_endpoint, settings.documents_store_user,
                               required(settings.documents_store_secret, "DOCUMENTS_STORE_SECRET"),
                               settings.objectstore_secure), settings.documents_bucket)
    scope = tenant_scope(SimpleNamespace(sessions=sessions, limit_defaults=load_defaults(settings.limits_file),
                                         jobs_client=client))
    store = S3ObjectStore(bucket)
    tenant = await _active_tenant(sessions)
    actor = Principal(tenant, Actor.USER, "yuk-denemesi", Role.OWNER, ())
    collections = CollectionsService(scope)
    documents = DocumentsService(scope, store, DbosIngestQueue(client), _NoLimit())
    archive = CollectionArchive(scope, store, StudioCollectionUsage(scope))
    collection = await collections.create(actor, f"yük-{uuid.uuid4().hex[:6]}", None, [])
    try:
        started = time.monotonic()
        uploaded: dict[uuid.UUID, float] = {}
        for i in range(COUNT):
            data = _text(i)
            r = await documents.upload(actor, collection.id, f"yuk-{i:03d}.txt", io.BytesIO(data), len(data), None)
            uploaded[r.document.id] = time.monotonic()
        upload_s = time.monotonic() - started
        ready_at: dict[uuid.UUID, float] = {}
        failed = 0
        while len(ready_at) + failed < COUNT:
            await asyncio.sleep(2)
            failed = 0
            for d in await documents.list(actor, collection.id):
                status = d.document.status.value
                if status == "ready" and d.document.id not in ready_at:
                    ready_at[d.document.id] = time.monotonic()
                failed += status == "failed"
        total_s = time.monotonic() - started
        took = sorted(ready_at[d] - uploaded[d] for d in ready_at)
        return {"documents": COUNT, "ready": len(ready_at), "failed": failed, "upload_s": round(upload_s, 1),
                "total_s": round(total_s, 1), "docs_per_min": round(len(ready_at) / total_s * 60, 1),
                "ready_after_s": {"p50": round(took[len(took) // 2], 1) if took else None,
                                  "p95": round(took[int(0.95 * (len(took) - 1))], 1) if took else None}}
    finally:
        await archive.archive(actor, collection.id)
        await archive.delete(actor, collection.id)
        await bucket.aclose()
        client.destroy()
        await engine.dispose()


print(json.dumps(asyncio.run(main()), indent=2))
