"""AR gerçek SQL: alt asistan olarak kullananlar (taslak ya da yayın sürümü, arşivdekiler hariç), süren koşu sayımı
(onay bekleyen dahil, iptal edilen hariç) ve iptal; arşiv bayrağı katalog okumasında."""
import json
import uuid

from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session
from modules.harness.adapters.pg_assistant_workload import PgAssistantWorkload
from modules.studio.adapters.pg_assistants import PgAssistantRepository


async def test_delegates_busy_runs_and_cancel(app_engine, tenants):
    acme = tenants["acme"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    async with tenant_session(sessions, acme) as s:
        uses = {"model": "strong", "system_prompt": "x", "tools": [],
                "delegates": [{"assistant": "hedef", "when": "gerektiğinde"}]}
        for slug, name, definition in (("hedef", "Hedef", {"model": "strong", "system_prompt": "x", "tools": []}),
                                       ("ust", "Üst", uses), ("eski", "Eski", uses)):
            await s.execute(text("INSERT INTO assistants (tenant_id, id, slug, name, definition) "
                                 "VALUES (:t, :i, :s, :n, CAST(:d AS jsonb))"),
                            {"t": acme, "i": uuid.uuid4(), "s": slug, "n": name, "d": json.dumps(definition)})
        repo = PgAssistantRepository(s, acme)
        eski = next(a for a in await repo.list() if a.slug == "eski")
        await repo.set_archived(eski.id, "kc-1")
        assert await repo.delegated_by("hedef") == ["Üst"]                       # arşivdeki sayılmaz
        assert (await repo.get(eski.id)).archived_at is not None
        for status, action in (("pending", None), ("running", None), ("interrupted", '{"type": "x"}'),
                               ("interrupted", None), ("success", None)):
            await s.execute(text("INSERT INTO runs (tenant_id, status, channel, model, assistant_slug, required_action)"
                                 " VALUES (:t, :st, 'api', 'assistant:hedef', 'hedef', CAST(:ra AS jsonb))"),
                            {"t": acme, "st": status, "ra": action})
        work = PgAssistantWorkload(s, acme)
        assert await work.busy_runs("hedef") == 3                                # iptal edilen ve biten hariç
        assert await work.cancel_runs("hedef") == 3 and await work.busy_runs("hedef") == 0
        assert await work.api_calls("hedef", 30) == 5
