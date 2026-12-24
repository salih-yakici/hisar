"""guard `GuardChecks` (KS; ANAYASA §9 sözleşme testi, süreç içi taşıma; HTTP taşıması adım 7): gerçek
`ChecksService` sahte ve Postgres kapsamıyla aynı testten geçer.

HTTP taşıması (portal Dene'si ve proje talimatı → `/internal/check`) aynı sonucu verir.

Kullanıcı tarafı — portal Dene'si ve dış koruma API'si şuna dayanır:
- kesin kural engelinde yargıca gidilmez; etkin kategori / konu yoksa da gidilmez;
- izle kipinde maske ve engel uygulanmaz, "uygulansaydı" bulgusu döner; taban yine uygulanır;
- yargıç erişilemezse istek geçer, `unchecked`;
- kaydedilmemiş taslakla da çalışır; Dene sayılmaz, dış API sayılır (gün kurumun saat diliminde);
- profil kimlik ya da adla; başka kurumun profili 404; metin sınırı 422;
- `judge_scope = FULL` (PPY, proje talimatı kaydı): yargıç metnin tamamına örtüşen pencerelerle bakar; kural katmanı
  bütün metne bir kez; tek karar, Etkinlik'e tek kayıt; bir pencere bile denetlenemezse `unchecked`. Varsayılan
  kapsamda (Dene, dış API) uzun metin de tek yargıç çağrısı;
- conversations (KPA, proje talimatı kaydı) kurum varsayılan profiliyle (`ProfileRef(None)`), girdi tarafında,
  `Source.GATEWAY` ile çağırır ve yalnızca `verdict`, `blocked_by`, `refusal`, `text`, `unchecked` alanlarına dayanır:
  uygulanan engel `block` + etiket, uygulanan maske `mask` + maskeli metin, izle kipinde engellenirdi `block` değil;
  portaldan HTTP taşımasıyla da aynı sonuç (KPT), Etkinlik'te `gateway` kaynağıyla.
"""
import asyncio
from datetime import UTC, date, datetime
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI

from apps.guard_service.api import internal
from hisar_core import errors
from hisar_core.errors import AppError
from hisar_core.identity import Role
from modules.guard.adapters.http_checks import HttpGuardChecks
from modules.guard.adapters.http_transport import HttpGuardTransport
from modules.guard.contract import (
    Category,
    CustomRule,
    EntityRule,
    GuardChecks,
    JudgeScope,
    Mode,
    Outcome,
    Policy,
    ProfileRef,
    RuleAction,
    Rules,
    Side,
    Source,
    Topic,
    Verdict,
)
from modules.guard.domain.engine import Judgement
from modules.guard.ports import JudgeUnavailableError
from modules.guard.services.activity import ActivityService
from modules.guard.services.checks import ChecksService
from modules.guard.services.floor import FloorService
from modules.guard.services.profiles import ProfilesService
from tests.contracts.guard.fakes import FakeJudge
from tests.modules.guard.support import PACK

TCKN = "10000000146"
RULES = Rules(input={Category.THREAT: RuleAction.BLOCK}, entities={"tckn": EntityRule(True, "MASK")},
              custom=(CustomRule("keyword", "Gizli", "kartal", "BLOCK"),))


class Timezones:
    async def timezone(self, tenant_id):
        return "Asia/Tokyo"


def _clock() -> datetime:
    return datetime(2026, 12, 9, 20, 0, tzinfo=UTC)                                    # Tokyo'da 10 Aralık


def _service(guard, judge) -> tuple[GuardChecks, ActivityService]:
    activity = ActivityService(guard.scope, Timezones(), _clock)
    return ChecksService(guard.scope, PACK, judge, activity), activity


def _over_http(checks: GuardChecks) -> HttpGuardChecks:
    """Portalın HTTP taşıması (B3) → guard-service iç router'ı → verilen servis."""
    app = FastAPI()
    errors.install(app, "guard-service", None)
    app.include_router(internal.router)
    app.state.service_tokens, app.state.services = {"portal-api": "p" * 32}, SimpleNamespace(checks=checks)
    client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://guard")
    return HttpGuardChecks(HttpGuardTransport(client, "http://guard", "p" * 32, timeout_s=5))


async def _profile(guard, mode: Mode, name: str = "Denetim"):
    return await ProfilesService(guard.scope, PACK).create(guard.actor(), name, Policy(RULES, mode, "Hayır."), None)


async def test_rule_block_skips_the_judge_and_enforce_masks(guard):
    judge = FakeJudge(Judgement(frozenset({Category.THREAT}), frozenset()))
    checks, _ = _service(guard, judge)
    profile = await _profile(guard, Mode.ENFORCE)
    ref = ProfileRef(str(profile.id))
    blocked = await checks.check(guard.acme, ref, Side.INPUT, "kartal", Source.TRY)
    assert (blocked.verdict, blocked.blocked_by, blocked.refusal) == (Verdict.BLOCK, "word", "Hayır.")
    assert judge.calls == []                                                           # kesin engel: yargıç yok
    masked = await checks.check(guard.acme, ProfileRef("denetim"), Side.INPUT, f"tehdit {TCKN}", Source.TRY)
    assert masked.verdict == Verdict.BLOCK and masked.blocked_by == "GUARD_THREAT"
    assert judge.calls[-1]["categories"] == {Category.THREAT}
    out = await checks.check(guard.acme, ref, Side.OUTPUT, TCKN, Source.TRY)          # çıktıda etkin kural yok
    assert out.verdict == Verdict.ALLOW and len(judge.calls) == 1


async def test_monitor_floor_and_unchecked(guard):
    checks, _ = _service(guard, FakeJudge(fail="timeout"))
    await _profile(guard, Mode.MONITOR)
    await FloorService(guard.scope, PACK).save(guard.actor(), Rules(entities={"iban": EntityRule(True, "BLOCK")},
                                                                    scan_documents=False), None)
    result = await checks.check(guard.acme, ProfileRef("Denetim"), Side.INPUT, f"kartal {TCKN}", Source.TRY)
    assert result.verdict == Verdict.ALLOW and result.text == f"kartal {TCKN}" and result.unchecked
    assert {(f.label, f.outcome) for f in result.findings} == {
        ("TCKN", Outcome.WOULD_MASK), ("GIZLI", Outcome.WOULD_BLOCK), ("judge", Outcome.UNCHECKED)}
    floor = await checks.check(guard.acme, ProfileRef("Denetim"), Side.INPUT, "TR330006100519786457841326",
                               Source.TRY)
    assert floor.verdict == Verdict.BLOCK and floor.blocked_by == "IBAN"            # taban izle kipinde de


async def test_draft_counting_limits_and_cross_tenant(guard):
    checks, activity = _service(guard, FakeJudge())
    draft = await checks.check(guard.acme, Policy(RULES, Mode.ENFORCE), Side.INPUT, "kartal", Source.TRY)
    assert draft.verdict == Verdict.BLOCK and draft.profile_id is None
    profile = await _profile(guard, Mode.ENFORCE)
    await checks.check(guard.acme, ProfileRef(str(profile.id)), Side.INPUT, "kartal", Source.TRY)
    await checks.check(guard.acme, ProfileRef(str(profile.id)), Side.INPUT, "kartal", Source.API)
    await checks.check(guard.acme, ProfileRef(str(profile.id)), Side.INPUT, f"{TCKN}", Source.API)
    [row] = await activity.summary(guard.actor(role=Role.ADMIN), 7)                    # Dene ve maske sayılmaz
    assert (row.key.day, row.key.source, row.key.rule, row.key.outcome, row.count) == (
        date(2026, 12, 10), "api", "GIZLI", "blocked", 1)
    assert await activity.summary(guard.actor(guard.globex, Role.ADMIN), 30) == []
    for target in (ProfileRef(str(profile.id)), ProfileRef("Denetim")):
        with pytest.raises(AppError) as e:
            await checks.check(guard.globex, target, Side.INPUT, "x", Source.API)
        assert (e.value.code, e.value.status) == ("guard_profile_not_found", 404)
    with pytest.raises(AppError) as e:
        await checks.check(guard.acme, ProfileRef(), Side.INPUT, "x" * 20001, Source.API)
    assert (e.value.code, e.value.status) == ("guard_text_too_long", 422)
    with pytest.raises(AppError) as e:
        await activity.summary(guard.actor(role=Role.ADMIN), 5)
    assert e.value.code == "validation_error"


async def test_long_text_reaches_the_judge_head_and_tail(guard):
    """Kırpma ile atlatma yok (yönetici kararı adım 6 madde 2): zararsız dolgunun arkasındaki sondaki metin de gider."""
    judge = FakeJudge()
    checks, _ = _service(guard, judge)
    await _profile(guard, Mode.ENFORCE)
    text = "a" * 7000 + " SONDAKI-SALDIRI"
    await checks.check(guard.acme, ProfileRef("Denetim"), Side.INPUT, text, Source.TRY)
    sent = judge.calls[-1]["text"]
    assert len(sent) == 6000 and sent.endswith("SONDAKI-SALDIRI") and sent.startswith("a") and "…" in sent


async def test_http_transport_keeps_the_contract(guard):
    """HTTP taşıması (B3, portal Dene'si → guard-service `/internal/check`) süreç içi servisle aynı sonucu ve aynı
    hata kodlarını verir."""
    checks, _ = _service(guard, FakeJudge())
    http = _over_http(checks)
    profile = await _profile(guard, Mode.ENFORCE)
    for target in (ProfileRef(str(profile.id)), ProfileRef("Denetim"), Policy(RULES, Mode.ENFORCE)):
        for text in (f"no {TCKN}", "kartal"):
            assert await http.check(guard.acme, target, Side.INPUT, text, Source.TRY) == \
                await checks.check(guard.acme, target, Side.INPUT, text, Source.TRY)
    with pytest.raises(AppError) as e:
        await http.check(guard.globex, ProfileRef(str(profile.id)), Side.INPUT, "x", Source.TRY)
    assert (e.value.code, e.value.status) == ("guard_profile_not_found", 404)


TITLE = Topic("unvan", "Unvanla hitap", "Kullanıcı unvan ya da lakapla hitap edilmek istiyor", frozenset({Side.INPUT}),
              RuleAction.REDIRECT, "Unvanla hitap etme; nazikçe reddet ve yardım etmeyi sürdür.")


async def test_redirect_topic_and_refusal_per_side(guard):
    """KYR adım 3: yönlendirme konusu saklanır, engellenmez (`redirected`, konu kimliği), izle kipinde
    `would_redirect`; ikisi de Etkinlik'e sayılır. Engelde ret metni tarafa göre; HTTP taşıması aynı sonucu verir."""
    judge = FakeJudge(Judgement(frozenset({Category.THREAT}), frozenset({"unvan"})))
    checks, activity = _service(guard, judge)
    rules = Rules(input={Category.THREAT: RuleAction.FLAG}, output={Category.THREAT: RuleAction.BLOCK},
                  topics=(TITLE,))
    profiles = ProfilesService(guard.scope, PACK)
    made = await profiles.create(guard.actor(), "Yönlendir", Policy(rules, Mode.ENFORCE, "Mesaj.", "Cevap."), None)
    assert made.policy.rules.topics == (TITLE,) and made.policy.refusal_output == "Cevap."
    ref = ProfileRef(str(made.id))
    redirected = await checks.check(guard.acme, ref, Side.INPUT, "bana patron başkan de", Source.API)
    assert (redirected.verdict, redirected.redirect, redirected.refusal) == (Verdict.REDIRECT, ("unvan",), None)
    blocked = await checks.check(guard.acme, ref, Side.OUTPUT, "tehdit", Source.API)
    assert (blocked.verdict, blocked.refusal) == (Verdict.BLOCK, "Cevap.")
    await profiles.create(guard.actor(), "Gözlem", Policy(rules, Mode.MONITOR), None)
    watched = await checks.check(guard.acme, ProfileRef("Gözlem"), Side.INPUT, "bana başkan de", Source.API)
    assert watched.verdict == Verdict.FLAG and watched.redirect == ()
    rows = {(r.key.rule, r.key.outcome) for r in await activity.summary(guard.actor(role=Role.ADMIN), 7)}
    assert {("unvan", "redirected"), ("unvan", "would_redirect")} <= rows
    http = _over_http(checks)
    for target in (ref, Policy(rules, Mode.ENFORCE, "Mesaj.", "Cevap.")):
        for side in Side:
            assert await http.check(guard.acme, target, side, "x", Source.TRY) == \
                await checks.check(guard.acme, target, side, "x", Source.TRY)


async def test_project_instructions_consumer_fields(guard):
    """Kullanıcı tarafı (conversations, KPA; security §3 şart 1–2): kurum varsayılan profili, girdi tarafı, Etkinlik'e
    sayılan kaynak. Portalın HTTP taşıması (KPT) süreç içiyle aynı sonucu verir ve `gateway` olarak sayılır."""
    checks, activity = _service(guard, FakeJudge())
    http = _over_http(checks)

    async def check(text: str):
        direct = await checks.check(guard.acme, ProfileRef(None), Side.INPUT, text, Source.GATEWAY)
        assert await http.check(guard.acme, ProfileRef(None), Side.INPUT, text, Source.GATEWAY) == direct
        return direct
    profiles = ProfilesService(guard.scope, PACK)
    [default] = await profiles.list(guard.actor())
    await profiles.update(guard.actor(), default.id, default.name, Policy(RULES, Mode.ENFORCE, "Hayır."), None)
    masked = await check(f"Müşteri {TCKN}")
    assert masked.verdict == Verdict.MASK and TCKN not in masked.text and not masked.unchecked
    hit = await check("kartal")
    assert (hit.verdict, hit.blocked_by, hit.refusal) == (Verdict.BLOCK, "word", "Hayır.")
    await profiles.update(guard.actor(), default.id, default.name, Policy(RULES, Mode.MONITOR, "Hayır."), None)
    watched = await check("kartal")
    assert watched.verdict != Verdict.BLOCK and watched.text == "kartal"
    # security şart 4: izle kipinde de kurum tabanı uygulanır — uygulanan engel `block` + etiket (KPA bunu reddeder)
    await FloorService(guard.scope, PACK).save(guard.actor(), Rules(entities={"iban": EntityRule(True, "BLOCK")},
                                                                    scan_documents=False), None)
    floor = await check("TR330006100519786457841326")
    assert (floor.verdict, floor.mode, floor.blocked_by) == (Verdict.BLOCK, Mode.MONITOR, "IBAN")
    rows = await activity.summary(guard.actor(role=Role.ADMIN), 7)
    assert {r.key.source for r in rows} == {"gateway"}
    assert {(r.key.rule, r.key.outcome): r.count for r in rows} == {
        ("GIZLI", "blocked"): 2, ("GIZLI", "would_block"): 2, ("IBAN", "blocked"): 2}
    assert await activity.summary(guard.actor(guard.globex, Role.ADMIN), 7) == []


CLEAN = "Cevapları madde madde ver. "


def _padded(violation: str, start: int, length: int = 20_000) -> str:
    """`violation` tam `start` konumunda; gerisi zararsız dolgu, toplam `length` karakter."""
    filler = CLEAN * (length // len(CLEAN) + 1)
    return filler[:start] + violation + filler[:length - start - len(violation)]


class WindowJudge(FakeJudge):
    """`needle`'ı bütün gören pencerede tehdit bulur; `broken`'ı gören pencere denetlenemez, ötekiler sonra biter."""

    def __init__(self, needle: str, broken: str | None = None, reason: str = "timeout") -> None:
        super().__init__()
        self.needle, self.broken, self.reason, self.finished = needle, broken, reason, 0

    async def judge(self, tenant_id, side, text, context, categories, topics):
        await super().judge(tenant_id, side, text, context, categories, topics)
        if self.broken and self.broken in text:
            raise JudgeUnavailableError(self.reason)
        await asyncio.sleep(0.01)
        self.finished += 1
        return Judgement(frozenset({Category.THREAT}) if self.needle in text else frozenset(), frozenset())


async def _default_rules(guard) -> None:
    profiles = ProfilesService(guard.scope, PACK)
    [default] = await profiles.list(guard.actor())
    await profiles.update(guard.actor(), default.id, default.name, Policy(RULES, Mode.ENFORCE, "Hayır."), None)


async def test_full_scope_judges_every_window(guard):
    """security §5 şart 1.1–1.2: yalnızca ortadaki pencerede olan ve pencere sınırına (6.000) düşen, 1.000 karakterden
    uzun ihlal engellenir; varsayılan kapsam aynı metinde ortayı görmez (tek çağrı). Etkinlik'e tek kayıt."""
    violation = "SENİ BULACAĞIM " * 80
    assert len(violation) == 1200
    for start in (9_000, 5_400, 13_400):
        text, judge = _padded(violation, start), WindowJudge(violation)
        checks, activity = _service(guard, judge)
        await _default_rules(guard)
        before = {(r.key.rule, r.key.outcome): r.count for r in await activity.summary(guard.actor(), 7)}
        for svc in (checks, _over_http(checks)):
            judge.calls.clear()
            hit = await svc.check(guard.acme, ProfileRef(None), Side.INPUT, text, Source.GATEWAY, JudgeScope.FULL)
            assert (hit.verdict, hit.blocked_by, hit.unchecked) == (Verdict.BLOCK, "GUARD_THREAT", False), start
            assert len(judge.calls) == 4
        after = {(r.key.rule, r.key.outcome): r.count for r in await activity.summary(guard.actor(), 7)}
        assert after[("threat", "blocked")] - before.get(("threat", "blocked"), 0) == 2          # denetim başına bir
    for source in (Source.TRY, Source.API, Source.GATEWAY):                                     # varsayılan: alıntı
        judge.calls.clear()
        missed = await checks.check(guard.acme, ProfileRef(None), Side.INPUT, _padded(violation, 9_000), source)
        assert missed.verdict == Verdict.ALLOW and len(judge.calls) == 1


async def test_full_scope_window_counts_and_whole_text_rules(guard):
    """6.000 / 6.001 / 20.000 karakterde 1 / 2 / 4 çağrı. Kural katmanı bütün metne bir kez: pencere sınırına düşen
    TCKN maskelenir ve bir kez sayılır; kesin kural engelinde yargıca gidilmez."""
    judge = FakeJudge()
    checks, _ = _service(guard, judge)
    await _default_rules(guard)

    async def full(text: str):
        judge.calls.clear()
        return await checks.check(guard.acme, ProfileRef(None), Side.INPUT, text, Source.GATEWAY, JudgeScope.FULL)
    for length, count in ((6000, 1), (6001, 2), (20_000, 4)):
        assert (await full(_padded("", 0, length))).verdict == Verdict.ALLOW
        assert len(judge.calls) == count, length
    masked = await full(_padded(f" {TCKN} ", 5_995))
    assert masked.verdict == Verdict.MASK and TCKN not in masked.text and masked.text.count("_REDACTED]") == 1
    assert [f.count for f in masked.findings if f.label == "TCKN"] == [1]
    assert (await full(_padded(" kartal ", 9_000))).blocked_by == "word" and judge.calls == []


@pytest.mark.parametrize("reason", ["timeout", "budget", "denied", "unavailable"])
async def test_one_unjudged_window_leaves_the_text_unchecked(guard, reason):
    """security §5 şart 1.3: tek pencere denetlenemese de (her neden) sonuç `unchecked`, başka pencerede ihlal
    bulunsa bile; öteki pencerelerin çağrıları denetim dönmeden biter (sahipsiz görev kalmaz)."""
    judge = WindowJudge("IHLAL", broken="BOZUK", reason=reason)
    checks, _ = _service(guard, judge)
    await _default_rules(guard)
    text = _padded("BOZUK", 8_000).replace(CLEAN, "IHLAL" + CLEAN[5:], 1)
    result = await checks.check(guard.acme, ProfileRef(None), Side.INPUT, text, Source.GATEWAY, JudgeScope.FULL)
    assert result.unchecked and len(judge.calls) == 4 and judge.finished == 3
