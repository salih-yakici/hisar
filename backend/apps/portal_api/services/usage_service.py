from __future__ import annotations

from collections.abc import Callable
from datetime import date

from apps.portal_api.domain.assistant_health import BUILTIN_NAMES
from apps.portal_api.ports import TenantScope
from hisar_core.identity import Principal, Role
from modules.platform.domain.api_key import EMBED_PURPOSE, PORTAL_CHAT_PURPOSE
from modules.platform.domain.usage import (
    NamedUsage,
    UsageReport,
    by_key,
    by_model,
    clean_range,
    fill_days,
    key_days,
    previous_range,
    price_days,
    relabel_models,
    total,
)
from modules.platform.ports import ApiKeyGateway, UsageSource


def assistant_tag(tenant_id, slug: str) -> str:
    """agent-service'in her model çağrısına koyduğu etiket (kiracıya özgü: başkası sorgulayamaz)."""
    return f"t:{tenant_id}:assistant:{slug}"


class UsageService:
    """Kurum kullanım raporu (ADR-018, docs/03 › Kullanım). Harcama iş bilgisidir: owner/admin."""

    def __init__(self, scope: TenantScope, usage: UsageSource, keys: ApiKeyGateway,
                 model_label: Callable[[str], str] = str) -> None:
        """`model_label`: LiteLLM geçmişindeki model adı → gösterilen ad (eski rol adları ve eski önekli adlar
        güncel ada). Harcama kurum fiyatıyla döner (liste × çarpan, ADR-030)."""
        self._scope, self._usage, self._keys = scope, usage, keys
        self._label = model_label

    async def report(self, actor: Principal, start: date | None, end: date | None, today: date) -> UsageReport:
        actor.require_role(Role.OWNER, Role.ADMIN)
        start, end = clean_range(start, end, today)
        async with self._scope(actor.tenant_id) as uow:
            team = await uow.tenants.litellm_team()
            assistants = await uow.assistants.list()
            billing = await uow.billing.get()
        if team is None:
            empty = fill_days([], start, end)
            return UsageReport(start, end, total(empty), total([]), empty, [], [], [])
        prev_start, prev_end = previous_range(start, end)
        days = price_days(relabel_models(await self._usage.team_days(team, prev_start, end), self._label),
                          billing.price_factor)
        current = fill_days([d for d in days if d.day >= start], start, end)
        previous = [d for d in days if d.day < start]
        keys = await self._keys.list_keys(team)
        names = {k.id: k.name for k in keys}
        portal = {k.id for k in keys if k.purpose == PORTAL_CHAT_PURPOSE}
        embed = frozenset(k.id for k in keys if k.purpose == EMBED_PURPOSE)
        # Yerleşik asistanlar (genel, doküman — ADR-037) da kendi etiketleriyle sayılır
        slugs = {**BUILTIN_NAMES, **{a.slug: a.name for a in assistants}}
        tags = {assistant_tag(actor.tenant_id, slug): (slug, name) for slug, name in slugs.items()}
        tag_totals = await self._usage.tag_totals(list(tags), start, end)
        per_assistant = sorted((NamedUsage(tags[t][1], m.priced(billing.price_factor), ref=tags[t][0])
                                for t, m in tag_totals.items() if m.requests),
                               key=lambda u: -u.metrics.requests)
        month = billing.to_customer(await self._keys.team_spend(team))
        return UsageReport(start, end, total(current), total(previous), current, by_model(current),
                           by_key(current, names, portal, embed), per_assistant,
                           billing.monthly_budget, round(month, 6), key_days(current, names, portal, embed))
