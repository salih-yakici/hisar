"""evaluation yan yana koşu (IAK Aşama 2; ANAYASA §9 sözleşme testi): `Evaluations.start(base=…)`, iptal, tahmin ve
işçideki `EvalRunner`. Aynı testler sahteye ve Postgres'e (`ev`, test_evaluations.py).

Kullanıcı tarafı şuna dayanır:
- formdaki ayar tabanla (kayıtlı taslak, test, yayın) tek işte koşar: iki bağlı koşu, 2 hak; dönen formun koludur;
- taslaksız başlatma `validation_error`, sürümsüz ortam `environment_empty`, aynı ayar `eval_same_settings`; koşu
  işçide yalnızca kayıtlı rolle yürür: rol yetmiyorsa `eval_role_insufficient`, kişinin izni yoksa `forbidden`. Hiçbirinde
  koşu, iş ve denetim kaydı kalmaz;
- önce sorulan kol soru ve tekrarla dönüşür; kaldığı yerden sürer; bitiş, ölümcül hata ve iptal iki kolu birden kapatır;
- yayın kapısı (`latest_done`) taban kolu saymaz; birlikte koşan kollarda süreye karar verilir.
"""
from __future__ import annotations

import asyncio

import pytest

from apps.portal_api.adapters.evaluation import eval_scope
from hisar_core.errors import AppError
from hisar_core.identity import Actor, Principal, Role
from hisar_core.limits import Limit
from hisar_core.permissions import Perm, permissions_for_role
from modules.connections.contract import ToolRule, evaluate
from modules.evaluation.contract import (
    EVAL_WORKFLOW,
    Criterion,
    EvalCase,
    EvalEstimate,
    ProbeReply,
    RunStatus,
    UndecidedReason,
)
from modules.evaluation.services.runner import EvalRunner
from modules.harness.domain.caller import CallerKey
from modules.harness.domain.run_context import run_context, split_version
from modules.studio.adapters.assistant_facts import AssistantFactsAdapter
from modules.studio.contract import Definition, fingerprint
from tests.contracts.conversations.support import audit_actions
from tests.contracts.evaluation.support import fake_probe
from tests.contracts.evaluation.test_evaluations import _fails, _limit, ev  # noqa: F401  (aynı fikstür)
from tests.contracts.studio.support import DEF

FORM = (Definition("strong", "Formdaki ayar", ()), [])
# Yargıçsız sorular: yalnızca davranış beklentisi
CASES = [EvalCase(f"Soru {i}?", max_steps=5) for i in range(2)]


class Probe:
    """Kimin sorulduğunu yazar: formun kolu "form", tabanın kopyası "taban", ortam sürümü "vN"."""

    def __init__(self, fail_at: int | None = None, code: str = "tenant_not_active") -> None:
        self.asked: list[tuple[str, str]] = []
        self.before = None
        self._fail_at, self._code = fail_at, code

    async def ask(self, actor, assistant_id, question, draft=None, version=None, eval_data=None, *, record=False):
        if self.before:
            await self.before(len(self.asked))
        if len(self.asked) == self._fail_at:
            raise AppError(self._code, 409, "x")
        arm = f"v{version}" if version else "form" if draft[0].system_prompt == FORM[0].system_prompt else "taban"
        self.asked.append((question, arm))
        await asyncio.sleep(0.003)                          # süresi 0 ms olan cevap ölçülmemiş sayılır
        return ProbeReply("cevap", (), tokens=100)


def _runner(side, probe) -> EvalRunner:
    return EvalRunner(eval_scope(side.scope, AssistantFactsAdapter), probe)


async def _arms(side, run_id):
    async with side.scope(side.acme) as uow:
        return await uow.evals.run_group(run_id)


async def _ready(ev, **kw):  # noqa: F811
    a = await ev.made.new(**kw)
    await ev.svc.replace_cases(ev.side.actor(), a.id, CASES)
    return a


@pytest.mark.parametrize(("base", "version"), [("draft", None), ("test", 1), ("production", 1)])
async def test_start_writes_two_linked_runs_and_one_job(ev, base, version):  # noqa: F811
    side, owner = ev.side, ev.side.actor()
    a = await _ready(ev, publish=True)
    run = await ev.svc.start(owner, a.id, draft=FORM, repeats=2, base=base)
    form, other = await _arms(side, run.id)
    assert (form.id, form.base_for_run_id, other.base_for_run_id) == (run.id, None, run.id)
    assert (form.total, other.total, form.repeats, other.repeats) == (4, 4, 2, 2)
    assert (other.target, other.version, other.fingerprint) == (base, version, fingerprint(DEF, ()))
    # Yalnızca kayıtlı taslak kopyalanır; sürüm kendi numarasıyla koşar
    assert other.draft == ({"definition": DEF.to_dict(), "collection_ids": []} if base == "draft" else None)
    assert [r.id for r in await _arms(side, other.id)] == [form.id, other.id]         # hangi kolla sorulursa sorulsun
    assert side.queued(EVAL_WORKFLOW) == [(str(side.acme), str(run.id))]
    assert (await audit_actions(side, side.acme)).count("assistant.eval_started") == 1
    assert [r.id for r in await ev.svc.runs(owner, a.id)] == [form.id, other.id]
    async with side.scope(side.acme) as uow:
        assert await uow.evals.runs_since(24) == 2                                    # iki hak
        assert (await uow.evals.active_run(a.id)).id == form.id
    async with side.scope(side.globex) as uow:
        assert await uow.evals.run_group(run.id) == []


async def test_rejected_start_leaves_nothing(ev):  # noqa: F811
    side, owner, s = ev.side, ev.side.actor(), ev.svc
    a = await _ready(ev)

    def person(role: Role, *perms: Perm, groups=()) -> Principal:
        return Principal(side.acme, Actor.USER, "kc-acme", role, groups, frozenset(p.value for p in perms))

    drafts = (Perm.CHAT_USE, Perm.CHAT_DRAFT)
    off = (Definition("strong", "Başka", (), guard_enabled=False), [])
    for call, expected in (
            (s.start(owner, a.id, base="draft"), ("validation_error", 422)),                      # taslak yok
            (s.start(owner, a.id, draft=FORM, target="test", base="draft"), ("validation_error", 422)),
            (s.start(owner, a.id, draft=FORM, base="test"), ("environment_empty", 409)),
            (s.start(owner, a.id, draft=(DEF, []), base="draft"), ("eval_same_settings", 422)),
            # Kişinin izni yok; izni var ama rolünden değil (işçi izni taşımaz)
            (s.start(person(Role.MEMBER, Perm.EVALUATION_MANAGE), a.id, draft=FORM, base="draft"), ("forbidden", 403)),
            (s.start(person(Role.MEMBER, Perm.EVALUATION_MANAGE, *drafts), a.id, draft=off, base="draft"),
             ("forbidden", 403)),
            (s.start(person(Role.MEMBER, Perm.EVALUATION_MANAGE, *drafts), a.id, draft=FORM, base="draft"),
             ("eval_role_insufficient", 403))):
        await _fails(call, expected)
    await _limit(side, Limit.EVAL_RUNS_PER_DAY, 1)                                    # 1 hak iki kola yetmez
    await _fails(s.start(owner, a.id, draft=FORM, base="draft"), ("eval_run_limit_reached", 429))
    assert await s.runs(owner, a.id) == [] and side.queued(EVAL_WORKFLOW) == []
    assert "assistant.eval_started" not in await audit_actions(side, side.acme)


async def test_saved_guard_off_draft_needs_permission_too(ev):  # noqa: F811
    """Taban kopyası da taslaktır: "Koruma kapalı" kayıtlı ayar formdaki ayar temiz olsa bile izin ister."""
    a = await _ready(ev, definition=Definition("strong", "Kapalı", (), guard_enabled=False))
    evaluator = Principal(ev.side.acme, Actor.USER, "kc-acme", Role.OWNER, (), frozenset(
        p.value for p in (Perm.EVALUATION_MANAGE, Perm.CHAT_USE, Perm.CHAT_DRAFT)))
    await _fails(ev.svc.start(evaluator, a.id, draft=FORM, base="draft"), ("forbidden", 403))
    assert (await ev.svc.start(ev.side.actor(), a.id, draft=FORM, base="draft")).base_for_run_id is None


async def test_runner_alternates_resumes_and_finishes_both(ev):  # noqa: F811
    side, owner, s = ev.side, ev.side.actor(), ev.svc
    a = await _ready(ev)
    run = await s.start(owner, a.id, draft=FORM, repeats=2, base="draft")
    crash = Probe(fail_at=3)
    crash.before = _raise_at(3)
    with pytest.raises(RuntimeError):                                                 # işçi üçüncü cevaptan sonra düştü
        await _runner(side, crash).execute(side.acme, run.id)
    rest = Probe()
    assert await _runner(side, rest).execute(side.acme, run.id) is RunStatus.DONE
    assert crash.asked + rest.asked == [("Soru 0?", "form"), ("Soru 0?", "taban"), ("Soru 1?", "taban"),
                                        ("Soru 1?", "form"), ("Soru 0?", "taban"), ("Soru 0?", "form"),
                                        ("Soru 1?", "form"), ("Soru 1?", "taban")]
    form, base = await _arms(side, run.id)
    assert [(r.status, r.done) for r in (form, base)] == [(RunStatus.DONE, 4)] * 2
    async with side.scope(side.acme) as uow:
        assert (await uow.evals.latest_done(a.id)).fingerprint == form.fingerprint     # yayın kapısı: taban sayılmaz
    for x, y in ((base, form), (form, base)):
        c = await s.compare(owner, a.id, x.id, y.id)
        duration = next(r for r in c.criteria if r.criterion is Criterion.DURATION)
        assert c.side_by_side and duration.reason is UndecidedReason.TOO_FEW_QUESTIONS  # DIFFERENT_TIMES değil


def _raise_at(n: int):
    async def before(asked: int) -> None:
        if asked == n:
            raise RuntimeError("süreç düştü")
    return before


@pytest.mark.parametrize("cancel_with", [0, 1])
async def test_cancel_from_either_arm_ends_both(ev, cancel_with):  # noqa: F811
    side, owner, s = ev.side, ev.side.actor(), ev.svc
    a, b = await _ready(ev), await _ready(ev)
    run = await s.start(owner, a.id, draft=FORM, base="draft")
    arm = (await _arms(side, run.id))[cancel_with]
    await _fails(s.cancel(owner, b.id, arm.id), ("not_found", 404))
    probe = Probe()

    async def cancel(asked: int) -> None:
        if asked == 1:
            assert (await s.cancel(owner, a.id, arm.id)).id == arm.id
    probe.before = cancel
    assert await _runner(side, probe).execute(side.acme, run.id) is RunStatus.CANCELLED
    assert len(probe.asked) == 2 and {r.status for r in await _arms(side, run.id)} == {RunStatus.CANCELLED}
    await s.start(owner, a.id, draft=FORM, base="draft")                              # etkin koşu kalmadı


async def test_cancel_during_the_last_answer_stays_cancelled(ev):  # noqa: F811
    """Son cevaptan sonra iptal denetlenmez; bitiş, iptal edilmiş kolları "bitti"ye çevirmez."""
    side, owner = ev.side, ev.side.actor()
    a = await _ready(ev)
    run = await ev.svc.start(owner, a.id, draft=FORM, base="draft")
    probe = Probe()

    async def cancel(asked: int) -> None:
        if asked == 2 * len(CASES) - 1:
            await ev.svc.cancel(owner, a.id, run.id)
    probe.before = cancel
    await _runner(side, probe).execute(side.acme, run.id)
    assert [(r.status, r.done) for r in await _arms(side, run.id)] == [(RunStatus.CANCELLED, len(CASES))] * 2


async def test_fatal_error_and_abort_end_both(ev):  # noqa: F811
    side, owner, s = ev.side, ev.side.actor(), ev.svc
    a = await _ready(ev)
    run = await s.start(owner, a.id, draft=FORM, base="draft")
    assert await _runner(side, Probe(fail_at=1)).execute(side.acme, run.id) is RunStatus.FAILED
    assert [(r.status, r.error) for r in await _arms(side, run.id)] == [(RunStatus.FAILED, "tenant_not_active")] * 2
    run = await s.start(owner, a.id, draft=FORM, base="draft")
    await _runner(side, Probe()).abort(side.acme, run.id)
    assert [(r.status, r.error) for r in await _arms(side, run.id)] == [(RunStatus.FAILED, "internal_error")] * 2


@pytest.mark.parametrize("base", ["draft", "test", "production"])
async def test_assistant_tool_rule_applies_to_both_arms(ev, base):  # noqa: F811
    """Yalnız bu asistana yazılmış araç kuralı iki kolda da eşleşir (KGD): çağrı planı gerçek, ad harness'in kuralıyla."""
    side, owner = ev.side, ev.side.actor()
    a, other = await _ready(ev, publish=True), await ev.made.new()
    run = await ev.svc.start(owner, a.id, draft=FORM, base=base)
    assert await _runner(side, fake_probe(side, ev.gw)).execute(side.acme, run.id) is RunStatus.DONE
    caller = CallerKey("sk", side.acme, "acme/portal", "t", purpose="portal-chat", user=owner.subject)
    effects = []
    for call in ev.gw.calls:
        ctx = run_context(caller, {"model": call["assistant"], "metadata": call["metadata"]}, approvals_possible=False)
        name = ctx.rule_slug(split_version(call["assistant"].removeprefix("assistant:"))[0])
        effects.append([evaluate([ToolRule(None, "Yasak", "jira", "*", (), "deny", assistants=(slug,))], "jira", "ara", {},
                                 name, ctx.channel, write=False).effect for slug in (a.slug, other.slug)])
    assert effects == [["deny", None]] * (2 * len(CASES))


async def test_estimate_from_finished_runs(ev):  # noqa: F811
    side, owner, s = ev.side, ev.side.actor(), ev.svc
    a = await _ready(ev)
    assert await s.estimate(owner, a.id, 1) == EvalEstimate(2, None, None, 10)        # geçmiş yok
    run = await s.start(owner, a.id, draft=FORM, base="draft")
    assert await _runner(side, Probe()).execute(side.acme, run.id) is RunStatus.DONE
    async with side.scope(side.acme) as uow:
        job, = await uow.evals.job_costs(a.id, 5)                                     # iki kol tek koşu
        assert (job.answers, job.mean_tokens) == (4, 100) and job.wall_ms > 0
    found = await s.estimate(owner, a.id, 3)
    assert (found.questions, found.tokens, found.runs_left) == (2, 1200, 8)           # 100 × 2 soru × 3 tekrar × 2
    await _fails(s.estimate(side.actor(role=Role.MEMBER), a.id, 1), ("forbidden", 403))
    await _fails(s.estimate(side.actor(side.globex), a.id, 1), ("assistant_not_found", 404))


def test_roles_that_try_drafts_manage_assistants():
    """`require_runnable` asistana erişimi bu yüzden ayrıca denetlemez; rol varsayılanları değişirse burada görünür."""
    for role in Role:
        perms = permissions_for_role(role.value)
        assert Perm.CHAT_DRAFT.value not in perms or Perm.ASSISTANTS_MANAGE.value in perms
