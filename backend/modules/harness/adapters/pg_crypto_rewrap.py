"""harness'in kalıcı şifreli kayıtları (SG F1.7, `make crypto-rewrap`): görev tetikleyici sırrı (`api-secrets`) ve
webhook imza sırrı (`webhook`). Kurum bağlamında (RLS); değer dönmez, yalnızca sayılar."""
from __future__ import annotations

from collections.abc import Callable
from uuid import UUID

from sqlalchemy import TextClause, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from hisar_core.crypto import TransitCrypto, is_current, rewrap_value
from hisar_core.db import tenant_session
from modules.harness.domain.webhook import secret_context

_TASKS = text("SELECT id, trigger_secret_enc AS v FROM agent_tasks "
              "WHERE tenant_id = :t AND trigger_secret_enc IS NOT NULL")
_TASKS_SET = text("UPDATE agent_tasks SET trigger_secret_enc = :v WHERE tenant_id = :t AND id = :i")
_HOOKS = text("SELECT id, secret AS v FROM tenant_webhooks WHERE tenant_id = :t AND secret <> ''")
_HOOKS_SET = text("UPDATE tenant_webhooks SET secret = :v WHERE tenant_id = :t AND id = :i")

_Job = tuple[TextClause, TextClause, TransitCrypto, Callable[[object], str]]   # okuma, yazma, şifre, bağlam


async def rewrap(sessions: async_sessionmaker[AsyncSession], tenant_id: UUID, api_secrets: TransitCrypto,
                 webhook: TransitCrypto, *, check: bool) -> tuple[int, int]:
    """(güncel biçimde olmayan, çevrilen)."""
    left = done = 0
    jobs: tuple[_Job, ...] = ((_TASKS, _TASKS_SET, api_secrets, lambda i: f"task-trigger:{i}"),
                              (_HOOKS, _HOOKS_SET, webhook, secret_context))
    for select, update, crypto, context in jobs:
        async with tenant_session(sessions, tenant_id) as s:
            rows = (await s.execute(select, {"t": tenant_id})).all()
        left += sum(not is_current(r.v) for r in rows)
        if check:
            continue
        for r in rows:
            new = await rewrap_value(crypto, r.v, context(r.id))
            if new is not None:
                async with tenant_session(sessions, tenant_id) as s:
                    await s.execute(update, {"v": new, "t": tenant_id, "i": r.id})
                done += 1
    return (left if check else 0), done
