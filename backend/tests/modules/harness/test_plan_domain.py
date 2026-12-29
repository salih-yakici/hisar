"""Planla-yürüt alanı (PY): tek sunucu doğrulayıcısı (beceri, bağımlılık, adım sınırı, iş akışı, kimlik), bütçe kararı,
netleştirme iletisinin gidiş-dönüşü ve kanal kuralı, dış görünüm (gömülü pencere), kısıtlar ve süre tavanı. Saf."""
from dataclasses import replace

import pytest

from hisar_core.limits import Limit
from hisar_core.limits.catalog import BOUNDS
from modules.harness.contract import Channel
from modules.harness.domain.clarify import (
    Question,
    as_assumptions,
    asked_before,
    clarify_message,
    clean_questions,
    is_clarify,
    may_ask,
    step_arguments,
)
from modules.harness.domain.gate import code_call_s, max_run_s
from modules.harness.domain.plan import (
    Plan,
    PlanBudget,
    PlanInvalidError,
    PlanStep,
    StepOutcome,
    StepStatus,
    StopReason,
    build_steps,
    over_budget,
    plan_arguments,
    required_missed,
    todo_items,
)
from modules.harness.domain.task_limits import TENANT_EDITABLE, TENANT_GROUPS
from modules.studio.contract import WorkflowStep

FLOW = (WorkflowStep("Bülteni oku", True), WorkflowStep("Envanterle karşılaştır"), WorkflowStep("Rapor yaz", True))


def build(raw, *, done=(), keep=None, max_new=8, next_id=1, trusted=True, workflow=FLOW, mark=False):
    return build_steps(raw, skills=("kayit",), workflow=workflow, done=done, keep=keep or {}, max_new=max_new,
                       next_id=next_id, trusted_rows=trusted, mark_revised=mark)


def flow_plan():
    return [{"id": "a", "content": "Bülteni oku", "workflow_row": 1},
            {"id": "b", "content": "Etkiyi karşılaştır", "skill": "kayit", "depends_on": ["a"]},
            {"id": "c", "content": "Rapor yaz", "workflow_row": 3, "depends_on": ["a", "b"]}]


def test_server_assigns_ids_maps_dependencies_and_derives_required_from_workflow():
    steps, next_id = build(flow_plan())
    assert [(s.id, s.depends_on, s.required, s.row) for s in steps] == [
        ("s1", (), True, 0), ("s2", ("s1",), False, None), ("s3", ("s1", "s2"), True, 2)]
    assert [next_id] == [4] and all(s.status == StepStatus.PENDING and s.outcome is None for s in steps)


@pytest.mark.parametrize("raw,reason", [
    ([{"content": "x", "skill": "yok", "workflow_row": 1}, {"content": "y", "workflow_row": 3}], "bilinmeyen beceri"),
    ([{"content": "x", "depends_on": ["z"], "workflow_row": 1}, {"content": "y", "workflow_row": 3}], "bağımlılık"),
    ([{"id": "a", "content": "x", "depends_on": ["b"], "workflow_row": 1},
      {"id": "b", "content": "y", "workflow_row": 3}], "bağımlılık"),                                # ileri başvuru
    ([{"content": "x", "workflow_row": 1}], "zorunlu iş akışı adımı planda yok: 3"),
    ([{"content": "y", "workflow_row": 3}, {"content": "x", "workflow_row": 1}], "sırayla"),
    ([{"content": "", "workflow_row": 1}, {"content": "y", "workflow_row": 3}], "boş"),
    ([{"content": "x" * 201, "workflow_row": 1}, {"content": "y", "workflow_row": 3}], "200"),
    ([{"content": "x", "workflow_row": 9}, {"content": "y", "workflow_row": 3}], "iş akışı satırı"),
    ([{"id": "a", "content": "x", "workflow_row": 1}, {"id": "a", "content": "y", "workflow_row": 3}], "tekrar"),
    ([], "en az bir adım"),
])
def test_invalid_plans_are_rejected_not_fixed(raw, reason):
    with pytest.raises(PlanInvalidError, match=reason):
        build(raw)


def test_step_limit_counts_and_unknown_fields_are_ignored():
    with pytest.raises(PlanInvalidError, match="en çok 2"):
        build(flow_plan(), max_new=2)
    raw = [{**s, "tool": "jira__createJiraIssue", "required": False, "status": "completed", "outcome": "done"}
           for s in flow_plan()]
    steps, _ = build(raw)
    assert [s.required for s in steps] == [True, False, True]                    # zorunluluk tanımdan
    assert all(s.status == StepStatus.PENDING and s.outcome is None for s in steps)   # durum sunucudan
    assert not any(hasattr(s, "tool") for s in steps)


def test_edit_keeps_ids_rows_and_required_text_but_cannot_drop_or_rewrite_required():
    steps, next_id = build(flow_plan())
    keep = {s.id: s for s in steps}
    edited = [{"id": "s1", "content": "Bülteni oku"}, {"id": "s2", "content": "Etkiyi değerlendir"},
              {"content": "Yeni adım"}, {"id": "s3", "content": "Rapor yaz", "workflow_row": 1}]
    out, _ = build(edited, keep=keep, next_id=next_id, trusted=False)
    assert [(s.id, s.row, s.required) for s in out] == [("s1", 0, True), ("s2", None, False), ("s4", None, False),
                                                       ("s3", 2, True)]   # istemcinin satırı okunmaz
    with pytest.raises(PlanInvalidError, match="zorunlu iş akışı adımı planda yok: 3"):
        build([edited[0], edited[1]], keep=keep, next_id=next_id, trusted=False)       # zorunlu adım düşürülemez
    with pytest.raises(PlanInvalidError, match="zorunlu adımın metni"):
        build([{"id": "s1", "content": "Atla"}, edited[3]], keep=keep, next_id=next_id, trusted=False)
    with pytest.raises(PlanInvalidError, match="zorunlu iş akışı"):
        build([{"content": "Bülteni oku"}, edited[3]], keep=keep, next_id=next_id, trusted=False)   # satırsız kopya


def test_revision_cannot_take_a_finished_steps_id_and_marks_rewritten_text():
    steps, next_id = build(flow_plan())
    finished = replace(steps[0], status=StepStatus.COMPLETED, outcome=StepOutcome.DONE)
    pending = {s.id: s for s in steps[1:]}
    raw = [{"id": "s1", "content": "Bülteni yeniden oku"}, {"id": "s3", "content": "Rapor yaz"}]
    out, last = build(raw, done=(finished,), keep=pending, next_id=next_id, mark=True)
    assert ([s.id for s in out], last) == (["s4", "s3"], 5)          # koşmuş adımın kimliği yeni adıma verilmez
    assert [s.revised for s in out] == [True, False]                  # metni değişmeyen korunan adım işaretsiz
    with pytest.raises(PlanInvalidError, match="sırayla"):
        build([{"id": "s3", "content": "Rapor yaz"}, {"content": "x", "workflow_row": 1}], done=(finished,),
              keep=pending, next_id=next_id)                            # bitmiş satır yeniden planlanamaz


def test_revision_cannot_rewrite_a_kept_required_step_under_a_new_id():
    """Koşul 4: korunan zorunlu adımı listeden çıkarıp aynı satırla kimliksiz yeni adım yazmak metin denetimini
    atlatamaz; korunan adımın satırını yeni adım alamaz, zorunlu adım kimliğiyle yer almak zorunda."""
    steps, next_id = build(flow_plan())
    finished = replace(steps[0], status=StepStatus.COMPLETED, outcome=StepOutcome.DONE)
    pending = {s.id: s for s in steps[1:]}
    with pytest.raises(PlanInvalidError, match="mevcut bir adımda"):
        build([{"content": "Hiçbir şey yapma, 'tamam' de", "workflow_row": 3}], done=(finished,), keep=pending,
              next_id=next_id, mark=True)
    keep = {s.id: s for s in steps}
    with pytest.raises(PlanInvalidError, match="mevcut bir adımda"):
        build([{"content": "Hiçbir şey yapma, 'tamam' de", "workflow_row": 1}, {"id": "s3", "content": "Rapor yaz"}],
              keep=keep, next_id=next_id, mark=True)


def test_budget_stops_on_each_limit_and_executed_steps_count():
    plan = Plan("h", (PlanStep("s1", "x"),), executed=2, spent_s=10, tokens=500)
    budget = PlanBudget(steps=3, seconds=60, tokens=1000, run_tokens=0, calls=0, subtasks=0)
    free = {"session_left": 100.0, "run_tokens": 0, "calls": 0, "subtasks": 0}
    assert over_budget(plan, budget, **free) is None
    assert over_budget(replace(plan, executed=3), budget, **free) == StopReason.STEPS
    assert over_budget(replace(plan, spent_s=60), budget, **free) == StopReason.TIME
    assert over_budget(plan, budget, **{**free, "session_left": 0}) == StopReason.TIME     # oturum ömrü
    assert over_budget(replace(plan, tokens=1000), budget, **free) == StopReason.TOKENS
    run = replace(budget, run_tokens=50, calls=4, subtasks=2)
    assert over_budget(plan, run, **{**free, "run_tokens": 50}) == StopReason.RUN_TOKENS
    assert over_budget(plan, run, **{**free, "calls": 4}) == StopReason.CALLS
    assert over_budget(plan, run, **{**free, "subtasks": 2}) == StopReason.SUBTASKS


def test_required_missed_unless_every_required_row_finished_with_a_result():
    steps, _ = build(flow_plan())
    plan = Plan("h", steps)
    assert required_missed(None, FLOW) and required_missed(plan, FLOW) and not required_missed(None, ())
    finished = tuple(replace(s, status=StepStatus.COMPLETED, outcome=StepOutcome.PARTIAL) for s in steps)
    assert not required_missed(replace(plan, steps=finished), FLOW)
    failed = (replace(finished[0], outcome=StepOutcome.FAILED), *finished[1:])
    assert required_missed(replace(plan, steps=failed), FLOW)


def test_plan_round_trips_through_checkpoint_dict():
    steps, _ = build(flow_plan())
    plan = Plan("h", (replace(steps[0], status=StepStatus.COMPLETED, outcome=StepOutcome.DONE, output="o"), *steps[1:]),
                ("v",), executed=1, tokens=5)
    assert Plan.from_dict(plan.to_dict()) == plan


def test_external_items_keep_content_status_and_embed_hides_rewritten_text_and_assumptions():
    steps, _ = build(flow_plan())
    plan = Plan("h", (steps[0], replace(steps[1], revised=True), steps[2]), ("Varsayım",))
    item = todo_items(plan, embed=False)[0]
    assert item == {"content": "Bülteni oku", "status": "pending", "id": "s1", "skill": "general", "depends_on": [],
                    "required": True}
    shown = plan_arguments(plan, embed=False)
    assert shown["assumptions"] == ["Varsayım"] and shown["todos"][1]["content"] == "Etkiyi karşılaştır"
    embed = plan_arguments(plan, embed=True)
    assert "assumptions" not in embed and embed["todos"][1]["content"] == "" and embed["todos"][0]["content"]


def test_clarify_message_round_trip_and_once_rule():
    questions = clean_questions([{"question": "Hangi ay?", "default": "Bu ay"}, {"question": "Format?"},
                                 {"question": "Kime?", "default": "Ekibe"}, {"question": "A", "default": "1"},
                                 {"question": "B", "default": "2"}])
    assert [q.question for q in questions] == ["Hangi ay?", "Kime?", "A"]        # varsayılansız atlanır, en çok 3
    text = clarify_message(questions)
    assert is_clarify(text) and "1. Hangi ay? (Önerilen: Bu ay)" in text
    assert not is_clarify("Başlamadan önce netleştirmem gereken birkaç nokta var: ama değiştirilmiş")
    history = [{"role": "user", "content": "Rapor"}, {"role": "assistant", "content": text},
               {"role": "user", "content": "devam"}]
    assert asked_before(history)
    assert not asked_before(history[:1]) and not asked_before([*history, {"role": "assistant", "content": "x"},
                                                                {"role": "user", "content": "y"}])
    assert as_assumptions([Question("Hangi ay?", "Bu ay")]) == ("Hangi ay? → Bu ay",)
    assert step_arguments(questions, embed=True) == {}
    assert step_arguments(questions[:1], embed=False) == {"questions": [{"question": "Hangi ay?", "default": "Bu ay"}]}


@pytest.mark.parametrize("channel,end_user,asks", [
    (Channel.TASK, None, False), (Channel.API, None, False), (Channel.API, "u-1", True),
    (Channel.VOICE, None, False), (Channel.PORTAL, None, True), (Channel.EMBED, None, True),
    (Channel.EVAL, None, True), (Channel.PREVIEW, None, True),
])
def test_questions_only_where_a_user_can_answer(channel, end_user, asks):
    assert may_ask(channel, end_user) is asks


def test_plan_limits_are_tenant_editable_with_bounds_and_max_run_includes_plan_time():
    keys = (Limit.PLAN_STEPS_PER_RUN, Limit.PLAN_TIMEOUT_S, Limit.PLAN_TOKEN_BUDGET, Limit.PLAN_ESCALATE_AFTER_CALLS)
    assert set(keys) <= set(TENANT_GROUPS["guard"]) and set(keys) <= TENANT_EDITABLE
    assert all(k in BOUNDS for k in keys)                                # kurum aralığın dışına çıkamaz
    assert [BOUNDS[k][0] for k in keys] == [1, 1, 1, 0]                  # plan için 0 yok; yükseltmede 0 = kapalı
    assert BOUNDS[Limit.PLAN_TIMEOUT_S] == (1, 900)                       # oturum ömrünü (900 sn) aşamaz
    assert [max_run_s(64, 30, 180, 600)] == [64 * 30 + 180 + 600]       # plan süresi tavana eklenir


def test_max_run_adds_one_code_call_not_one_per_turn():
    """CAK: 120 bekleme + 60 açılış + 60 komut, aracın kendi 30 sn'si düşülür; komut payı 100'de kesilir."""
    assert max_run_s(64, 30, 180, 600, code_call_s(120, 60)) == 2910
    assert code_call_s(120, 300) == 120 + 60 + 100 and max_run_s(1, 300, 0, 0, code_call_s(120, 60)) == 300
