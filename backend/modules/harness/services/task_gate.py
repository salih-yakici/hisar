"""Kademe 3'ün kapısını görevin kiracı işleminde toplar (OT O3, ADR-075): yayındaki sürüm (studio), `auto` kuralları
ve bağlantı kimliği (connections), değerlendirme (evaluation) — sözleşmeler üzerinden; kurallar saf (`domain.autonomy`).
Portal (kapı listesi, istek, onay) ve tetik (yeniden denetim) aynı yolu kullanır."""
from __future__ import annotations

from datetime import UTC, datetime

from hisar_core.limits import Limit
from modules.connections.contract import AUTO_CHANNELS
from modules.evaluation.contract import tool_matches
from modules.harness.domain.autonomy import AutoTool, EvalFacts, GateCheck, Thresholds, check
from modules.harness.domain.tasks import AgentTask


async def gate_checks(uow, task: AgentTask) -> tuple[list[GateCheck], dict]:
    """Kapının satırları ve dondurulacak hâl (istek parmak izi için). Asistan yoksa / yayında değilse kural yok."""
    assistant = await uow.assistants.get(task.assistant_id)
    limits = await uow.effective_limits()
    thresholds = Thresholds(limits[Limit.TASK_AUTONOMY_MIN_SCORE], limits[Limit.TASK_AUTONOMY_MAX_UNSTABLE_PCT],
                            limits[Limit.TASK_AUTONOMY_MIN_REPEATS], limits[Limit.TASK_AUTONOMY_EVAL_MAX_AGE_DAYS],
                            limits[Limit.TASK_AUTONOMY_CASES_PER_TOOL])
    if assistant is None or assistant.published_fingerprint is None:
        return check([], None, thresholds, datetime.now(UTC)), {}
    published = await uow.assistants.version(assistant.id, assistant.published_version) \
        if assistant.published_version is not None else None
    if published is None:
        return check([], None, thresholds, datetime.now(UTC)), {}
    bound = set(published.definition.mcp)      # yayındaki sürümün bağlantıları (taslakta eklenen sayılmaz)
    connections = {c.slug: c for c in await uow.mcp.list() if c.slug in bound}
    rules = [r for r in await uow.tool_rules.list()
             if r.effect == "auto" and r.enabled and r.connection in connections
             and (not r.assistants or assistant.slug in r.assistants)
             and (not r.channels or set(r.channels) & set(AUTO_CHANNELS))]
    tools = sorted({AutoTool(r.connection, connections[r.connection].name, r.tool,
                             connections[r.connection].identity_mode in ("user", "mixed")) for r in rules},
                   key=lambda t: (t.connection, t.tool))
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
              "rules": sorted(f"{r.id}:{r.position}" for r in rules), "instructions": task.instructions}
    return check(tools, facts, thresholds, datetime.now(UTC)), frozen
