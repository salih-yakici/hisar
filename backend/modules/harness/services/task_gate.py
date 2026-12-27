"""Kademe 3'ün kapısını görevin kiracı işleminde toplar (OT O3, ADR-075): yayındaki sürüm (studio), `auto` kuralları
ve bağlantı kimliği (connections), değerlendirme (evaluation) — sözleşmeler üzerinden; kurallar saf (`domain.autonomy`).
Portal (kapı listesi, istek, onay) ve tetik (yeniden denetim) aynı yolu kullanır."""
from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any

from hisar_core.limits import Limit
from modules.connections.contract import AUTO_CHANNELS
from modules.evaluation.contract import tool_matches
from modules.harness.domain.autonomy import (
    AutoTool,
    EvalFacts,
    FullThresholds,
    GateCheck,
    History,
    Thresholds,
    check,
    check_full,
)
from modules.harness.domain.tasks import AUTONOMOUS, FULL, AgentTask
from modules.harness.ports import TaskUnit
from modules.studio.contract import write_connections


async def gate_checks(uow: TaskUnit, task: AgentTask,
                      level: int = AUTONOMOUS) -> tuple[list[GateCheck], dict[str, Any]]:
    """Kapının satırları ve dondurulacak hâl (istek parmak izi için). Asistan yoksa / yayında değilse kural yok.
    `level` 4 (OT O4): araçlar onaylı yazma listesinden, ölçüm eşiği daha sıkı, kademe 3 geçmişi ve kurum izni."""
    full = level == FULL
    assistant = await uow.assistants.get(task.assistant_id)
    limits = await uow.effective_limits()
    score = limits[Limit.TASK_FULL_MIN_SCORE] if full else limits[Limit.TASK_AUTONOMY_MIN_SCORE]
    thresholds = Thresholds(score, limits[Limit.TASK_AUTONOMY_MAX_UNSTABLE_PCT],
                            limits[Limit.TASK_AUTONOMY_MIN_REPEATS], limits[Limit.TASK_AUTONOMY_EVAL_MAX_AGE_DAYS],
                            limits[Limit.TASK_AUTONOMY_CASES_PER_TOOL])
    now = datetime.now(UTC)
    extra = await _full_checks(uow, task, limits, now) if full else []
    if assistant is None or assistant.published_fingerprint is None:
        return check([], None, thresholds, now, full=full) + extra, {}
    published = await uow.assistants.version(assistant.id, assistant.published_version) \
        if assistant.published_version is not None else None
    if published is None:
        return check([], None, thresholds, now, full=full) + extra, {}
    # Yayındaki sürümün yazmaya açık bağlantıları (ARC; taslakta eklenen sayılmaz): kademe 3 kuralı da 4 aracı da
    bound = set(write_connections(published.definition))
    connections = {c.slug: c for c in await uow.mcp.list() if c.slug in bound}
    rules = [r for r in await uow.tool_rules.list()
             if r.effect == "auto" and r.enabled and r.connection in connections
             and (not r.assistants or assistant.slug in r.assistants)
             and (not r.channels or set(r.channels) & set(AUTO_CHANNELS))]
    pairs = ({(c.slug, tool) for c in connections.values() for tool in c.write_tools} if full
             else {(r.connection, r.tool) for r in rules})
    tools = sorted({AutoTool(slug, connections[slug].name, tool, connections[slug].links_users())
                    for slug, tool in pairs}, key=lambda t: (t.connection, t.tool))
    run = await uow.evals.latest_done_matching(assistant.id, assistant.published_fingerprint)
    facts = None
    if run is not None:
        cases = await uow.evals.run_cases(run.id)
        questions = max(1, run.total // max(1, run.repeats))
        facts = EvalFacts(round(100 * run.passed / run.total) if run.total else 0,
                          round(100 * run.unstable / questions), run.repeats, run.finished_at,
                          {t.tool: sum(1 for c in cases if any(
                              tool_matches(e.tool, f"mcp:{t.connection_name}/{t.tool}") for e in c.expect_tools))
                           for t in tools})
    frozen = {"assistant": str(assistant.id), "version": assistant.published_fingerprint,
              "rules": sorted(f"{r.id}:{r.position}" for r in rules), "instructions": task.instructions,
              **({"level": FULL, "tools": sorted(f"{t.connection}/{t.tool}" for t in tools)} if full else {})}
    return check(tools, facts, thresholds, now, full=full) + extra, frozen


async def _full_checks(uow: TaskUnit, task: AgentTask, limits: Mapping[Limit, int], now: datetime) -> list[GateCheck]:
    window = max(1, limits[Limit.TASK_FULL_MIN_DAYS])
    since, lowerings, writes, failed = await uow.tasks.autonomy_history(
        task.id, window, limits[Limit.TOOL_CALL_TIMEOUT_S])
    return check_full(History(task.level, since, lowerings, writes, failed),
                      FullThresholds(limits[Limit.TASK_FULL_MIN_DAYS], limits[Limit.TASK_FULL_MIN_AUTO_WRITES],
                                     limits[Limit.TASK_FULL_MAX_FAILURE_PCT], limits[Limit.TASK_FULL_MAX_LOWERINGS]),
                      org_on=await uow.tasks.full_autonomy(),
                      platform_on=bool(limits[Limit.TASK_FULL_AUTONOMY_ALLOWED]), now=now)
