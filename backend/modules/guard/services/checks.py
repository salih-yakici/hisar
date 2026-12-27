"""Metin denetimi (KS, `GuardChecks`): Dene (kaydedilmemiş taslak da) ve dış koruma API'si aynı motoru kullanır.

Sıra: metin sınırı → profil (+ taban) → kural katmanı → uygulanan engel yoksa ve o tarafta etkin kategori / konu varsa
yargıç → karar → Etkinlik (Dene hariç). Yargıç yapılamazsa (K3) istek geçer, `unchecked`. `JudgeScope.FULL`'da
metnin pencereleri paralel yargılanır, bulguları tek kararda birleşir. Metin saklanmaz, loglanmaz.
"""
from __future__ import annotations

import asyncio
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.limits import Limit
from modules.guard.contract import CheckResult, JudgeScope, Pack, Policy, ProfileRef, Rules, Side, Source
from modules.guard.domain.decision import decide
from modules.guard.domain.engine import Judgement, Targets, merged, rule_pass, targets
from modules.guard.domain.floor import effective
from modules.guard.domain.policy import EMPTY_FLOOR, floor_from_json, validated_policy
from modules.guard.domain.report import CheckReport, breakdown
from modules.guard.domain.segments import judge_excerpt, judge_windows
from modules.guard.ports import GuardCheckScope, GuardCheckUnit, Judge, JudgeUnavailableError, ProfileRecord
from modules.guard.services.activity import ActivityService
from modules.guard.services.profiles import NOT_FOUND, ensure_default, to_profile


async def resolve(uow: GuardCheckUnit, ref: ProfileRef, pack: Pack) -> ProfileRecord:
    """Kurum varsayılanı, kimlik ya da ad; başka kurumun profili bulunamaz (404)."""
    if ref.value is None:
        return await ensure_default(uow, pack)
    try:
        found = await uow.guard_profiles.get(UUID(ref.value))
    except ValueError:
        found = await uow.guard_profiles.find(ref.value)
    if found is None:
        raise AppError(*NOT_FOUND)
    return found


class ChecksService:
    def __init__(self, scope: GuardCheckScope, pack: Pack, judge: Judge, activity: ActivityService) -> None:
        self._scope, self._pack, self._judge, self._activity = scope, pack, judge, activity

    async def _target(self, tenant_id: UUID, target: ProfileRef | Policy,
                      text: str) -> tuple[Policy, UUID | None, Rules]:
        async with self._scope(tenant_id) as uow:
            limits = await uow.effective_limits()
            if len(text) > limits[Limit.GUARD_CHECK_MAX_CHARS]:
                raise AppError("guard_text_too_long", 422,
                               f"Metin en çok {limits[Limit.GUARD_CHECK_MAX_CHARS]} karakter olmalı")
            stored = await uow.guard_floor.get()
            floor = floor_from_json(stored.rules) if stored else EMPTY_FLOOR
            if isinstance(target, Policy):
                return validated_policy(target, self._pack, limits[Limit.GUARDRAIL_RULES_PER_TENANT],
                                        limits[Limit.GUARD_TOPICS_PER_PROFILE]), None, floor
            profile = to_profile(await resolve(uow, target, self._pack), self._pack)
            return profile.policy, profile.id, floor

    async def check(self, tenant_id: UUID, target: ProfileRef | Policy, side: Side, text: str,
                    source: Source, judge_scope: JudgeScope = JudgeScope.EXCERPT) -> CheckResult:
        return (await self.report(tenant_id, target, side, text, source, judge_scope)).result

    async def _judged(self, tenant_id: UUID, side: Side, windows: tuple[str, ...], asked: Targets) -> Judgement | None:
        """Pencerelerin birleşik kararı; biri denetlenemediyse None. Bütün çağrılar beklenir (biri düşse de ötekiler
        sahipsiz kalmaz); her biri yargıcın kendi süre sınırında."""
        found: list[Judgement] = []
        unavailable = False
        for answer in await asyncio.gather(*(self._judge.judge(tenant_id, side, w, "", asked.categories, asked.topics)
                                             for w in windows), return_exceptions=True):
            if isinstance(answer, JudgeUnavailableError):
                unavailable = True
            elif isinstance(answer, BaseException):
                raise answer
            else:
                found.append(answer)
        return None if unavailable else merged(found)

    async def report(self, tenant_id: UUID, target: ProfileRef | Policy, side: Side, text: str,
                     source: Source, judge_scope: JudgeScope = JudgeScope.EXCERPT) -> CheckReport:
        """`check` + kırılım (dış API): yargıca sorulan kategori / konular ve kural bulguları."""
        policy, profile_id, floor = await self._target(tenant_id, target, text)
        eff = effective(policy, floor, semantic=True)
        rules = rule_pass(eff, self._pack, text, side)
        asked = targets(eff, side)
        judgement: Judgement | None = None
        unchecked = False
        if rules.applied.blocked is None and asked:
            windows = judge_windows(text) if judge_scope == JudgeScope.FULL else (judge_excerpt(text),)
            judgement = await self._judged(tenant_id, side, windows, asked)
            unchecked = judgement is None
        result = decide(eff, side, text, rules, judgement, asked, unchecked=unchecked, profile_id=profile_id)
        await self._activity.record(tenant_id, profile_id, source, result.findings)
        return breakdown(eff, side, result, asked)
