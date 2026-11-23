"""harness tabloları: `HarnessTables` (portalın kiracı işlemine bağlanan fabrika), içindeki `GeneratedFiles` ve
`ActionWriteCounts` (ANAYASA §9 sözleşme testi; H20 adım 10, ADR-042, KK-C; DZ3 A1). Aynı testler sahte kapsama
(`FakeRunStats`, `FakeGeneratedFiles`, `FakeWebhooks`, `FakeMemory`, `FakeTasks`, `FakeWorkload`, `FakeActions`) ve
Postgres'e (`PgHarnessTables`; RLS). Koşu özetleri `test_run_stats.py`, webhook ayarları `test_webhook_settings.py`.

Kullanıcı tarafı — portal (indirme, değer raporu, görevler, bellek, arşiv etkisi, dört göz) şuna dayanır:
- fabrika aynı kiracı işleminde `runs`, `generated_files`, `webhooks`, `memory`, `tasks`, `workload`, `actions`
  depolarını verir; sahte depoların yöntemleri ve parametre adları gerçeğinkiyle aynı (portal testleri sahteyle
  koşar); bir depoya yazılan aynı işlemde ötekilerden okunur;
- üretilen dosya yalnızca kendi kurumunda bulunur (başka kurumun ya da olmayan kimlik None); betik taşıyabilen tür
  `application/octet-stream` olarak sunulur;
- yazma sayımı asistan kısa adı → (çalıştırılan, reddedilen), karar zamanı aralıkta olanlar; bekleyen ve başarısız
  sayılmaz; görevin onaysız yazması yalnızca başarılı olanlar; başka kurumun sayımı boş.
"""
from __future__ import annotations

import inspect
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from modules.harness.adapters.pg_action_approvals import PgActionApprovals
from modules.harness.adapters.pg_assistant_workload import PgAssistantWorkload
from modules.harness.adapters.pg_generated_files import PgGeneratedFileRepository
from modules.harness.adapters.pg_memory import PgMemoryRepository
from modules.harness.adapters.pg_run_stats import PgAssistantRunRepository
from modules.harness.adapters.pg_tasks import PgTaskRepository
from modules.harness.adapters.pg_webhook_settings import PgWebhookRepository
from modules.harness.contract import ActionWriteCounts, GeneratedFile, GeneratedFiles, HarnessTables
from tests.contracts.harness import fakes
from tests.contracts.harness.support import sql, tables

PAIRS = {"runs": (PgAssistantRunRepository, fakes.FakeRunStats),
         "generated_files": (PgGeneratedFileRepository, fakes.FakeGeneratedFiles),
         "webhooks": (PgWebhookRepository, fakes.FakeWebhooks), "memory": (PgMemoryRepository, fakes.FakeMemory),
         "tasks": (PgTaskRepository, fakes.FakeTasks), "workload": (PgAssistantWorkload, fakes.FakeWorkload),
         "actions": (PgActionApprovals, fakes.FakeActions)}


def _methods(cls) -> dict[str, list[str]]:
    return {n: list(inspect.signature(f).parameters) for n, f in inspect.getmembers(cls, inspect.isfunction)
            if not n.startswith("_")}


async def test_factory_gives_the_tables_in_one_transaction(scope):
    url = f"https://hook-{uuid4().hex[:8]}.test/h"
    async with tables(scope, scope.acme) as t:
        made: HarnessTables = t
        for name, (real, fake) in PAIRS.items():
            assert isinstance(getattr(made, name), fake if scope.fake else real), name
        hook = await made.webhooks.create(url, ("run.completed",), "whsec_x", "kc-acme")
        assert (await made.webhooks.get(hook)).url == url          # aynı işlemde okunur
        assert await made.generated_files.get(uuid4()) is None
        assert await made.tasks.get(uuid4()) is None
        await made.webhooks.delete(hook)


def test_fake_tables_have_the_real_methods():
    """Portal testleri sahte depolarla koşar: yöntem adları ve parametreleri gerçeğinkiyle aynı olmalı."""
    for name, (real, fake) in PAIRS.items():
        assert _methods(fake) == _methods(real), name


async def _file(side, tenant, content_type: str) -> GeneratedFile:
    name, at = f"rapor-{uuid4().hex[:6]}.xlsx", datetime.now(UTC).replace(microsecond=0)
    if side.fake:
        f = GeneratedFile(uuid4(), "kc-acme", "veri", name, 4, content_type, f"gen/{name}", at, at + timedelta(days=1))
        side.world.__dict__.setdefault("generated_files", {})[f.id] = (tenant, f)
        return f
    (row,) = await sql(side, tenant, """
        INSERT INTO generated_files (tenant_id, user_subject, assistant_slug, name, size, content_type, object_key,
                                     created_at, expires_at)
        VALUES (:t, 'kc-acme', 'veri', :n, 4, :ct, :k, :at, :exp) RETURNING id""",
        n=name, ct=content_type, k=f"gen/{name}", at=at, exp=at + timedelta(days=1))
    return GeneratedFile(row.id, "kc-acme", "veri", name, 4, content_type, f"gen/{name}", at, at + timedelta(days=1))


async def test_generated_files(scope):
    sheet = await _file(scope, scope.acme, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    page = await _file(scope, scope.acme, "text/html")
    try:
        async with tables(scope, scope.acme) as t:
            files: GeneratedFiles = t.generated_files
            assert await files.get(sheet.id) == sheet
            got = await files.get(page.id)
            assert await files.get(uuid4()) is None
        assert sheet.served_type == sheet.content_type and got.served_type == "application/octet-stream"
        async with tables(scope, scope.globex) as t:
            assert await t.generated_files.get(sheet.id) is None
    finally:
        if not scope.fake:
            await sql(scope, scope.acme, "DELETE FROM generated_files WHERE tenant_id = :t AND id IN (:a, :b)",
                      a=sheet.id, b=page.id)


async def test_action_write_counts(scope):
    """Karar zamanı aralığı: başka testlerin satırları karışmasın diye geçmişte, teste özgü bir saat."""
    start = datetime(2001, 1, 1, tzinfo=UTC) + timedelta(minutes=uuid4().int % 500_000)
    end, inside, outside = start + timedelta(hours=1), start + timedelta(minutes=5), start + timedelta(hours=2)
    slug, quiet = f"yaz-{uuid4().hex[:6]}", f"red-{uuid4().hex[:6]}"
    task = None
    if scope.fake:
        scope.world.__dict__.setdefault("write_counts", {})[scope.acme] = {"writes": {slug: (2, 1), quiet: (0, 1)},
                                                                         "auto": 2}
    else:
        decisions = [(slug, "approved", inside), (slug, "approved", inside), (slug, "rejected", inside),
                     (slug, "pending", None), (slug, "failed", inside), (slug, "approved", outside),
                     (quiet, "rejected", inside)]
        for assistant, status, decided in decisions:
            await sql(scope, scope.acme, """
                INSERT INTO mcp_pending_actions (tenant_id, user_subject, assistant_slug, connection_slug, tool,
                                                 status, expires_at, decided_at)
                VALUES (:t, 'kc-acme', :a, 'ik-sistemi', 'izin_talebi', :s, :exp, :d)""",
                a=assistant, s=status, exp=end, d=decided)
        (row,) = await sql(scope, scope.acme, """
            INSERT INTO agent_tasks (tenant_id, name, assistant_id, instructions, cron, owner_subject)
            VALUES (:t, :n, gen_random_uuid(), 'Yaz', '0 9 * * *', 'kc-acme') RETURNING id""", n=f"Görev {slug}")
        task = row.id
        for ok, at in ((True, inside), (True, inside), (False, inside), (None, inside), (True, outside)):
            await sql(scope, scope.acme, """
                INSERT INTO task_auto_writes (tenant_id, task_id, run_id, connection, tool, args_hash, ok, created_at)
                VALUES (:t, :task, gen_random_uuid(), 'ik-sistemi', 'izin_talebi', repeat('b', 64), :ok, :at)""",
                task=task, ok=ok, at=at)
    try:
        async with tables(scope, scope.acme) as t:
            counts: ActionWriteCounts = t.actions
            assert await counts.write_counts(start, end) == ({slug: (2, 1), quiet: (0, 1)}, 2)
        async with tables(scope, scope.globex) as t:
            assert await t.actions.write_counts(start, end) == ({}, 0)
    finally:
        if task is not None:                                  # görevin yazmaları görevle gider (FK CASCADE)
            await sql(scope, scope.acme, "DELETE FROM mcp_pending_actions WHERE tenant_id = :t AND "
                                         "assistant_slug IN (:a, :b)", a=slug, b=quiet)
            await sql(scope, scope.acme, "DELETE FROM agent_tasks WHERE tenant_id = :t AND id = :i", i=task)
