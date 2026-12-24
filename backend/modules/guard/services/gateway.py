"""Geçit koruma ucu (KS › Geçit akışı; LiteLLM 1.103.11 Generic Guardrail API): `hisar-koruma` (istek ve cevap: kural
katmanı + çıktı anlamı), `hisar-koruma-anlam` (istek: girdi anlamı, `stage: semantic`) ve `hisar-koruma-yonlendir`
(istek: girdi yönlendirmesi olan profilde girdi anlamı ve talimat, `stage: redirect`; `redirect_stage.py`, KYR).

0. Resim (GR, ek katman; `image_gate.py`): istekte her aşamada, takımsız çıkıştan ve 2'den önce; engel `image_input`.
1. Kurum `user_api_key_team_id`'den (`TEAM_CACHE_S`; "bulunamadı" da önbellekte). Takımsız / tanınmayan → geçer,
   sayılmaz, metinsiz `guard.no_tenant`.
2. Profil, anlamsal anahtar, girdi kipi ve "Koruma kapalı" yalnızca imzalı koruma belirtecinden (`aud = guard-service`,
   imzalayan `guard-agent` / `guard-runs`, `tid` = takımın kurumu). İddiasız belirteç = kurum varsayılanı, anlamsal
   açık, girdi kipi yok, koruma açık. Geçersiz ya da başka kurumun belirteci yok sayılır (`guard.foreign_token`), kurum
   varsayılanı uygulanır. `enabled: false` (KYR, asistanda "Koruma kapalı"): profil kuralları ve ret metni yok, kurum
   tabanı kip ne olursa olsun uygulanır (`effective(…, enabled=False)`).
   Kurum "Korumayı tamamen kapat" dediyse (`LoadedPolicy.disabled`, KYR) bütün aşamalar `NONE`: kural, maske, yargıç
   ve sayım yok; gösterge `outcome="disabled"`.
3. Kural katmanı her turda bütün metne; uygulanan engel varsa yargıca gidilmez. Araç sonucu `scan_documents`, çıktı
   `scan_output` ile. Araç argümanı hiçbir yolda maskelenmez (TL kararı F2): geçmiş asistan iletisinin argümanı
   denetlenmez, cevaptaki argümana yalnızca ENGEL (JSON metin yaprakları, `messages.argument_text`).
4. Anlam: girdide kip iddiasına göre (ADR-104 ek 4; `messages.input_text`): `judge` son kullanıcı metni (istek nasıl
   biterse bitsin), `skip` hiç; iddia yoksa ya da `judge`'da roller bilinmiyorsa yalnızca istek kullanıcı iletisiyle
   bitiyorsa son ileti. Çıktıda yeni biten cümleler (önceki bağlamla).
   Uygulanan kurallarda hedef yoksa (izle kipi) yargıç beklenmez, arka planda koşar ve sayılır.
5. Sayım: akışta (tür, etiket, sonuç) çağrı ve taraf başına bir kez (`services/streams.py`); girdide yalnızca son
   iletinin bulguları.
6. Akışta bekletme: kesim noktası kural eşleşmesini ve maske etiketini bölmez (`segments.complete_length`).
Metin ve ret metni loglanmaz; log ve göstergede kurum, profil, etiket, taraf ve sayı.
"""
from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Callable, Coroutine, Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Any
from uuid import UUID

from hisar_core.job_token import Claim
from hisar_core.metrics import GUARD_CHECKS
from modules.guard.contract import (
    GUARD_ENABLED_CLAIM,
    GUARD_INPUT_CLAIM,
    GUARD_PROFILE_CLAIM,
    GUARD_SEMANTIC_CLAIM,
    CheckResult,
    Finding,
    GuardInputMode,
    Outcome,
    Pack,
    RuleResult,
    Side,
    Source,
    Verdict,
    rule_spans,
)
from modules.guard.domain.decision import decide
from modules.guard.domain.engine import (
    Judgement,
    RulePass,
    Targets,
    enforced_targets,
    gateway_tool_arguments_pass,
    rule_pass,
    targets,
)
from modules.guard.domain.expiring import ExpiringCache
from modules.guard.domain.floor import Effective, effective
from modules.guard.domain.images import IMAGE_LABEL
from modules.guard.domain.messages import TOOL, Row, argument_text, input_text, text_roles, tool_arguments
from modules.guard.domain.policy import REFUSAL_MAX
from modules.guard.domain.redirect import has_redirect
from modules.guard.domain.segments import (
    complete_length,
    holdback,
    judge_context,
    judge_excerpt,
    new_sentences,
    prefix_digest,
)
from modules.guard.ports import Judge, JudgeUnavailableError, StreamStates
from modules.guard.services.activity import ActivityService
from modules.guard.services.image_gate import ImageGate
from modules.guard.services.redirect_stage import JudgeHooks, RedirectCall, RedirectStage
from modules.guard.services.rules import LoadedPolicy, PolicyLoader
from modules.guard.services.streams import StreamTracker, stream_key
from modules.platform.contract import TenantGuard

log = logging.getLogger("hisar.guard")
BLOCK_REASON = "Content blocked: {label} ({side})"  # harness ve geçit hata eşlemesi etiketi ve tarafı okur (KSD)
NO_TENANT = "no_tenant"
PROTECTION_OFF = "disabled"      # kurum anahtarı kapalı (gösterge sonucu; kurum etiketi yok)
TEAM_CACHE_S = 60
KEY_HASH_LOG_CHARS = 12          # logda anahtar özetinin kısaltılmışı (anahtarı tanımaya yeter, özeti açmaz)
_NO_TARGETS = Targets(frozenset(), ())
TokenVerifier = Callable[[str | None], tuple[UUID, dict[str, Claim]] | None]


class Stage(StrEnum):
    """Geçitteki koruyucu (`additional_provider_specific_params.stage`)."""
    RULES = "rules"                  # hisar-koruma: kural katmanı + çıktı anlamı
    SEMANTIC = "semantic"            # hisar-koruma-anlam: girdi anlamı
    REDIRECT = "redirect"            # hisar-koruma-yonlendir: girdi yönlendirmesi olan profilde girdi anlamı + talimat


class Action(StrEnum):
    """Generic Guardrail API yanıt eylemi (LiteLLM 1.103.11)."""
    NONE = "NONE"
    BLOCKED = "BLOCKED"
    INTERVENED = "GUARDRAIL_INTERVENED"


@dataclass(frozen=True)
class GatewayCall:
    side: Side
    stage: Stage
    texts: tuple[str, ...]
    rows: tuple[Row, ...] | None = None
    tool_calls: tuple[object, ...] = ()
    call_id: str | None = None
    team_id: str | None = None
    key_hash: str | None = None
    token: str | None = None
    images: tuple[object, ...] = ()  # LiteLLM `images` (resim adresleri, GR)


@dataclass(frozen=True)
class GatewayAnswer:
    action: Action
    texts: tuple[str, ...] | None = None
    holdback: tuple[int, ...] | None = None
    blocked_reason: str | None = None
    structured_messages: tuple[Row, ...] | None = None
    label: str | None = None         # yalnızca log: engel etiketi (ileti ret metni taşıyabilir, loglanmaz)


@dataclass(frozen=True)
class _Ctx:
    tenant_id: UUID
    loaded: LoadedPolicy
    eff: Effective
    call: GatewayCall
    input_mode: GuardInputMode | None


class TeamTenants:
    """LiteLLM takımı → kurum (platform `tenant_of_team`); bulunamayan takım da önbellekte (arama
    bütün kurumlara bakar)."""

    def __init__(self, guard: TenantGuard, clock: Callable[[], float] = time.monotonic) -> None:
        self._guard = guard
        self._cache: ExpiringCache[str, UUID | None] = ExpiringCache(TEAM_CACHE_S, clock)

    async def tenant(self, team_id: str) -> UUID | None:
        if (cached := self._cache.get(team_id)) is not None:
            return cached[0]
        found = await self._guard.tenant_of_team(team_id)
        self._cache.put(team_id, found)
        return found


Selection = tuple[UUID | None, bool, GuardInputMode | None, bool]
_DEFAULT_SELECTION: Selection = (None, True, None, True)


def selection(claims: Mapping[str, Claim]) -> Selection:
    """İmzalı koruma belirtecinin iddiaları → (profil, anlamsal, girdi kipi, açık). İddiasız: kurum varsayılanı,
    anlamsal açık, girdi kipi yok, koruma açık (bugünkü kural). Tanınmayan kip değeri iddiasız sayılır; "Koruma kapalı"
    yalnızca `enabled: false` iddiasıyla (KYR; başka değer açık)."""
    try:
        profile = UUID(str(claims[GUARD_PROFILE_CLAIM])) if claims.get(GUARD_PROFILE_CLAIM) else None
    except ValueError:
        profile = None
    semantic, claimed = claims.get(GUARD_SEMANTIC_CLAIM), claims.get(GUARD_INPUT_CLAIM)
    mode = next((m for m in GuardInputMode if m == claimed), None)
    return profile, semantic if isinstance(semantic, bool) else True, mode, claims.get(GUARD_ENABLED_CLAIM) is not False


def _empty(text: str) -> RulePass:
    nothing = RuleResult(text, None, ())
    return RulePass(nothing, nothing)


def _blocked(result: CheckResult, side: Side) -> GatewayAnswer:
    """Engel iletisi taraf ekiyle (cevaptaki araç argümanı engeli de `output`) ve tarafın ret metniyle (KYR, ADR-104
    Ek 6 madde 4): metin tek satıra (CR ve U+2028 dahil bütün boşluklar tek boşluk) ve `REFUSAL_MAX`'a indirilir."""
    refusal = " ".join((result.refusal or "").split())[:REFUSAL_MAX].rstrip()
    reason = BLOCK_REASON.format(label=result.blocked_by, side=side.value)
    return GatewayAnswer(Action.BLOCKED, blocked_reason=f"{reason}: {refusal}" if refusal else reason,
                         label=result.blocked_by)


class GatewayService:
    def __init__(self, tenants: TeamTenants, verify: TokenVerifier, loader: PolicyLoader, pack: Pack, judge: Judge,
                 activity: ActivityService, streams: StreamStates, redirects: RedirectStage,
                 images: ImageGate) -> None:
        self.tenants, self.verify, self.loader, self.pack = tenants, verify, loader, pack
        self.judge, self.activity, self.streams = judge, activity, StreamTracker(streams)
        self.redirects, self.images = redirects, images
        self._tasks: set[asyncio.Task[None]] = set()

    async def check(self, call: GatewayCall) -> GatewayAnswer:
        tenant = await self.tenants.tenant(call.team_id) if call.team_id else None
        if call.side == Side.INPUT and (problem := await self.images.problem(tenant, call.images, call.rows)):
            GUARD_CHECKS.labels(call.stage, call.side.value, Verdict.BLOCK.value).inc()
            log.info("guard.image_block", extra={"tenant_id": str(tenant), "reason": problem.value})
            reason = BLOCK_REASON.format(label=IMAGE_LABEL, side=Side.INPUT.value)
            return GatewayAnswer(Action.BLOCKED, blocked_reason=reason, label=IMAGE_LABEL)
        if tenant is None:
            GUARD_CHECKS.labels(call.stage, call.side.value, NO_TENANT).inc()
            log.info("guard.no_tenant", extra={"key_hash": (call.key_hash or "")[:KEY_HASH_LOG_CHARS]})
            return GatewayAnswer(Action.NONE)
        profile_id, semantic, mode, enabled = self._selection(tenant, call.token)
        loaded = await self.loader.load(tenant, profile_id)
        if loaded.disabled:
            GUARD_CHECKS.labels(call.stage, call.side.value, PROTECTION_OFF).inc()
            return GatewayAnswer(Action.NONE)
        eff = effective(loaded.policy, loaded.floor, semantic=semantic, enabled=enabled)
        ctx = _Ctx(tenant, loaded, eff, call, mode)
        if call.stage == Stage.REDIRECT:
            answer, verdict = await self._redirect(ctx)
        elif call.stage == Stage.SEMANTIC:
            answer, verdict = await self._semantic_input(ctx)
        elif call.side == Side.INPUT:
            answer, verdict = await self._rules_input(ctx)
        else:
            answer, verdict = await self._output(ctx)
        GUARD_CHECKS.labels(call.stage, call.side.value, verdict.value).inc()
        if answer.action == Action.BLOCKED:
            log.info("guard.block", extra={"tenant_id": str(tenant), "profile_id": str(loaded.profile_id),
                                           "label": answer.label, "side": call.side.value})
        return answer

    def _selection(self, tenant: UUID, token: str | None) -> Selection:
        """(profil, anlamsal, girdi kipi, açık); belirteç yoksa ya da geçersizse kurum varsayılanı, anlamsal açık, kip
        yok, koruma açık (başka kurumun "Koruma kapalı" iddiası da yok sayılır)."""
        if not token:
            return _DEFAULT_SELECTION
        verified = self.verify(token)
        if verified is None or verified[0] != tenant:
            log.warning("guard.foreign_token", extra={"tenant_id": str(tenant)})
            return _DEFAULT_SELECTION
        return selection(verified[1])

    # --- istek: kural katmanı -----------------------------------------------------------------------------------

    def _input_pass(self, eff: Effective, text: str, role: str) -> RulePass:
        if role != TOOL:
            return rule_pass(eff, self.pack, text, Side.INPUT)
        if not eff.observed.scan_documents:
            return _empty(text)
        both = rule_pass(eff, self.pack, text, Side.INPUT)
        return both if eff.applied.scan_documents else RulePass(RuleResult(text, None, ()), both.observed)

    async def _rules_input(self, ctx: _Ctx) -> tuple[GatewayAnswer, Verdict]:
        call, eff = ctx.call, ctx.eff
        roles = text_roles(call.texts, call.rows)
        passes = [self._input_pass(eff, t, r) for t, r in zip(call.texts, roles, strict=True)]
        last = passes[-1] if passes else _empty("")
        result = decide(eff, Side.INPUT, call.texts[-1] if call.texts else "", last, None, _NO_TARGETS)
        block = next((p for p in passes if p.applied.blocked is not None), None)
        if block is not None:
            blocked = decide(eff, Side.INPUT, "", block, None, _NO_TARGETS)
            # geçmişteki engel yalnızca engel olarak sayılır (son ileti dışındaki bulgular yeniden sayılmaz)
            await self._record(ctx, blocked.findings if block is last else
                               [f for f in blocked.findings if f.outcome == Outcome.BLOCKED])
            return _blocked(blocked, Side.INPUT), Verdict.BLOCK
        await self._record(ctx, result.findings)
        texts = tuple(p.applied.text for p in passes)
        if texts != call.texts:
            return GatewayAnswer(Action.INTERVENED, texts=texts), Verdict.MASK
        return GatewayAnswer(Action.NONE), result.verdict

    # --- istek: anlam katmanı -----------------------------------------------------------------------------------

    async def _semantic_input(self, ctx: _Ctx) -> tuple[GatewayAnswer, Verdict]:
        asked = targets(ctx.eff, Side.INPUT)        # girdi yönlendirmesi varsa anlam `redirect` aşamasında (tek yargı)
        call = ctx.call
        text = input_text(call.texts, call.rows, ctx.input_mode) if asked and not has_redirect(ctx.eff) else None
        if text is None:
            return GatewayAnswer(Action.NONE), Verdict.ALLOW
        if not enforced_targets(ctx.eff, Side.INPUT):
            self._later(self._judge_and_count(ctx, Side.INPUT, text, "", asked))
            return GatewayAnswer(Action.NONE), Verdict.ALLOW
        result = await self._judged(ctx, Side.INPUT, text, "", asked, _empty(text))
        await self._record(ctx, result.findings)
        if result.blocked_by:
            return _blocked(result, Side.INPUT), Verdict.BLOCK
        return GatewayAnswer(Action.NONE), result.verdict

    async def _redirect(self, ctx: _Ctx) -> tuple[GatewayAnswer, Verdict]:
        call = ctx.call
        if call.side != Side.INPUT:      # yönlendirme yalnızca istekte (`pre_call`)
            return GatewayAnswer(Action.NONE), Verdict.ALLOW
        hooks = JudgeHooks(lambda t, asked: self._judged(ctx, Side.INPUT, t, "", asked, _empty(t)),
                           lambda findings: self._record(ctx, findings),
                           lambda t, asked: self._later(self._judge_and_count(ctx, Side.INPUT, t, "", asked)))
        judged = input_text(call.texts, call.rows, ctx.input_mode)
        out = await self.redirects.run(RedirectCall(ctx.tenant_id, ctx.loaded.profile_id, ctx.eff, call.texts,
                                                    call.rows, judged, call.key_hash), hooks)
        if out.blocked is not None:
            return _blocked(out.blocked, Side.INPUT), Verdict.BLOCK
        action = Action.NONE if out.rows is None else Action.INTERVENED
        return GatewayAnswer(action, structured_messages=out.rows), out.verdict

    # --- cevap ----------------------------------------------------------------------------------------------------

    async def _output(self, ctx: _Ctx) -> tuple[GatewayAnswer, Verdict]:
        call, eff = ctx.call, ctx.eff
        key = self._key(ctx)
        state = await self.streams.state(key, call.texts)
        for a in tool_arguments(call.tool_calls):
            arg = gateway_tool_arguments_pass(eff, self.pack, argument_text(a))
            result = decide(eff, Side.OUTPUT, a, arg, None, _NO_TARGETS)
            await self._count_stream(ctx, result.findings)
            if result.blocked_by:
                return _blocked(result, Side.OUTPUT), Verdict.BLOCK
        judged, findings, out, verdict = dict(state.judged), list[Finding](), list[str](), Verdict.ALLOW
        asked, enforced = targets(eff, Side.OUTPUT), bool(enforced_targets(eff, Side.OUTPUT))
        digests = dict(state.digests)
        for i, text in enumerate(call.texts):
            rules = rule_pass(eff, self.pack, text, Side.OUTPUT)
            spans = rule_spans(eff.applied, self.pack, text)
            done = judged.get(i, 0)
            fresh, context = new_sentences(text, done, spans), judge_context(text, done)
            judged[i] = max(done, complete_length(text, spans))
            digests[i] = prefix_digest(text, judged[i])
            if rules.applied.blocked is None and fresh and asked and enforced:
                result = await self._judged(ctx, Side.OUTPUT, fresh, context, asked, rules, full=text)
            else:
                result = decide(eff, Side.OUTPUT, text, rules, None, asked)
                if rules.applied.blocked is None and fresh and asked:
                    self._later(self._judge_and_count(ctx, Side.OUTPUT, fresh, context, asked))
            findings += result.findings
            if result.blocked_by:
                await self.streams.save(key, judged, digests)
                await self._count_stream(ctx, findings)
                return _blocked(result, Side.OUTPUT), Verdict.BLOCK
            out.append(result.text)
            verdict = max(verdict, result.verdict, key=_VERDICT_ORDER.index)
        await self.streams.save(key, judged, digests)
        await self._count_stream(ctx, findings)
        # LiteLLM bekletmeyi dönen (maskeli) metne uygular: kesim maske etiketini ve eşleşmeyi bölmez
        held = tuple(holdback(t, rule_spans(eff.applied, self.pack, t)) for t in out)
        if tuple(out) != call.texts:
            return GatewayAnswer(Action.INTERVENED, texts=tuple(out), holdback=held), Verdict.MASK
        return GatewayAnswer(Action.NONE, holdback=held), verdict

    # --- yargıç ve sayım ------------------------------------------------------------------------------------------

    async def _judged(self, ctx: _Ctx, side: Side, text: str, context: str, asked: Targets, rules: RulePass, *,
                      full: str | None = None) -> CheckResult:
        judgement: Judgement | None = None
        unchecked = False
        try:
            judgement = await self.judge.judge(ctx.tenant_id, side, judge_excerpt(text), context, asked.categories,
                                               asked.topics)
        except JudgeUnavailableError:
            unchecked = True
        return decide(ctx.eff, side, full if full is not None else text, rules, judgement, asked, unchecked=unchecked,
                      profile_id=ctx.loaded.profile_id)

    async def _judge_and_count(self, ctx: _Ctx, side: Side, text: str, context: str, asked: Targets) -> None:
        """İzle kipi: yargıç beklenmez; sonuç (yalnızca anlam bulguları) sonradan sayılır."""
        result = await self._judged(ctx, side, text, context, asked, _empty(text))
        if side == Side.INPUT:
            await self._record(ctx, result.findings)
        else:
            await self._count_stream(ctx, result.findings)

    def _later(self, job: Coroutine[Any, Any, None]) -> None:
        task = asyncio.create_task(job)
        self._tasks.add(task)
        task.add_done_callback(self._done)

    def _done(self, task: asyncio.Task[None]) -> None:
        self._tasks.discard(task)
        if not task.cancelled() and (exc := task.exception()) is not None:
            log.error("guard.background_failed", exc_info=exc)

    async def drain(self) -> None:
        """Arka plandaki yargıç işleri bitene kadar bekler (kapanış ve testler)."""
        if self._tasks:
            await asyncio.gather(*self._tasks, return_exceptions=True)

    @staticmethod
    def _key(ctx: _Ctx) -> str | None:
        return stream_key(ctx.tenant_id, ctx.call.key_hash, ctx.call.call_id)

    async def _count_stream(self, ctx: _Ctx, findings: Sequence[Finding]) -> None:
        """Cevap tarafı: çağrı başına bir kez sayılır (atomik küme); çağrı kimliği yoksa doğrudan."""
        await self._record(ctx, await self.streams.fresh(self._key(ctx), findings))

    async def _record(self, ctx: _Ctx, findings: Sequence[Finding]) -> None:
        await self.activity.record(ctx.tenant_id, ctx.loaded.profile_id, Source.GATEWAY, findings)


_VERDICT_ORDER = [Verdict.ALLOW, Verdict.FLAG, Verdict.REDIRECT, Verdict.MASK, Verdict.BLOCK]
