from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime, time
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from apps.shared.views.assistant_health import BUILTIN_NAMES
from apps.shared.views.days import Clock, tenant_today
from apps.shared.views.ports import ViewScope
from hisar_core.identity import Principal
from hisar_core.limits import Limit
from hisar_core.permissions import Perm
from modules.platform.contract import (
    EMBED_PURPOSE,
    PORTAL_CHAT_PURPOSE,
    NamedUsage,
    UsageReport,
    by_key,
    by_model,
    chat_token_price,
    clean_range,
    fill_days,
    key_days,
    previous_range,
    price_days,
    relabel_models,
    total,
)
from modules.platform.ports import ApiKeyGateway, UsageSource

USERS_MAX = 500                  # kişi kırılımında en çok satır (en çok kullananlar)


def month_start(today: date, timezone: str) -> datetime:
    """Kişi bütçesinin dönemi: kurumun saat dilimindeki takvim ayı (harness'ın denetimiyle aynı; DZ3 A5)."""
    return datetime.combine(today.replace(day=1), time.min, ZoneInfo(timezone))


def assistant_tag(tenant_id: UUID, slug: str) -> str:
    """agent-service'in her model çağrısına koyduğu etiket (kiracıya özgü: başkası sorgulayamaz)."""
    return f"t:{tenant_id}:assistant:{slug}"


class UsageService:
    """Kurum kullanım raporu (ADR-018, docs/03 › Kullanım). Harcama iş bilgisidir: owner/admin."""

    def __init__(self, scope: ViewScope, usage: UsageSource, keys: ApiKeyGateway,
                 now: Clock, model_label: Callable[[str], str] = str) -> None:
        """`model_label`: LiteLLM geçmişindeki model adı → gösterilen ad (eski rol adları ve eski önekli adlar
        güncel ada). Harcama kurum fiyatıyla döner (liste × çarpan, ADR-030)."""
        self._scope, self._usage, self._keys = scope, usage, keys
        self._label, self._now = model_label, now

    async def report(self, actor: Principal, start: date | None, end: date | None) -> UsageReport:
        """Günlük maliyet LiteLLM'in günleriyle (UTC; satıcı API'si dilim almıyor, docs/11); "bugün" kurumun."""
        actor.require(Perm.ANALYTICS_VIEW)
        async with self._scope(actor.tenant_id) as uow:
            start, end = clean_range(start, end, tenant_today(await uow.tenants.timezone(), self._now()))
            team = await uow.tenants.litellm_team()
            assistants = await uow.assistants.list()
            billing = await uow.billing.get()
        if team is None:
            empty = fill_days([], start, end)
            return UsageReport(start, end, total(empty), total([]), empty, [], [], [])
        prev_start, _ = previous_range(start, end)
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

    async def users(self, actor: Principal, start: date | None, end: date | None) -> dict[str, Any]:
        """Kişi başına kullanım (KK): portal sohbeti, önizleme ve görev koşuları; dönem toplamı, bu ayki token
        (bütçe çubuğu) ve yaklaşık harcama (dönemin sohbet modeli token fiyatıyla, kurum fiyatı). Silinmiş üyenin
        kimliği koşudan silinir (KVKK); kimliği üyelerde bulunmayan satırda e-posta boş döner."""
        actor.require(Perm.ANALYTICS_VIEW)
        async with self._scope(actor.tenant_id) as uow:
            tz = await uow.tenants.timezone()
            today = tenant_today(tz, self._now())
            start, end = clean_range(start, end, today)
            rows = await uow.runs.users(start, end, USERS_MAX, timezone=tz)
            month = await uow.runs.tokens_since(month_start(today, tz))
            members = {u.subject: u for u in await uow.users.list()}
            limits = await uow.effective_limits()
            team = await uow.tenants.litellm_team()
            billing = await uow.billing.get()
        price = 0.0
        if team is not None and rows:
            price = chat_token_price(price_days(await self._usage.team_days(team, start, end), billing.price_factor))
        out: list[dict[str, Any]] = []
        for r in rows:
            member = members.get(r["user_subject"])
            tokens = r["prompt_tokens"] + r["completion_tokens"]
            out.append({
                "user_id": member.id if member else None, "email": member.email if member else None,
                "role": member.role.value if member else None, "runs": r["runs"],
                "prompt_tokens": r["prompt_tokens"], "completion_tokens": r["completion_tokens"], "tokens": tokens,
                "spend": round(tokens * price, 4), "errors": r["errors"], "assistants": r["assistants"],
                "last_at": r["last_at"], "month_tokens": month.get(r["user_subject"], 0)})
        return {"start": start, "end": end, "users": out, "members": len(members),
                "monthly_tokens": limits[Limit.USER_MONTHLY_TOKENS], "warn_pct": limits[Limit.USER_BUDGET_WARN_PCT]}

    async def mine(self, actor: Principal) -> dict[str, Any]:
        """Kişinin kendi bu ayki kullanımı ve sınırı (KK; herkes kendini görür): sohbette uyarı için."""
        async with self._scope(actor.tenant_id) as uow:
            limits = await uow.effective_limits()
            limit = limits[Limit.USER_MONTHLY_TOKENS]
            tz = await uow.tenants.timezone()
            used = (await uow.runs.tokens_since(month_start(tenant_today(tz, self._now()), tz),
                                                actor.subject)).get(actor.subject, 0) if limit > 0 else 0
        return {"month_tokens": used, "monthly_tokens": limit, "warn_pct": limits[Limit.USER_BUDGET_WARN_PCT]}
