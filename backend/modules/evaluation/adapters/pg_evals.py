"""evaluation deposunun Postgres uygulaması (göç 0015, 0040): RLS + her sorguda açık tenant_id (ANAYASA §7.1).
Çağıranın açık transaction'ında çalışır (`EvalRecordsFor`, `EvalUnit`)."""
from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from dataclasses import replace
from typing import Any
from uuid import UUID

from sqlalchemy import Row, text
from sqlalchemy.ext.asyncio import AsyncSession

from hisar_core.db import affected
from hisar_core.errors import AppError
from modules.evaluation.contract import (
    CaseResult,
    EvalCase,
    EvalRun,
    EvalTarget,
    LastEval,
    MockSpec,
    RunActor,
    RunStatus,
    ToolExpectation,
    Verdict,
)
from modules.evaluation.domain.cases import clean_cases, norm
from modules.evaluation.domain.estimate import JobCost

LOCK_CLASS = 24_001             # iki anahtarlı danışma kilidinin sınıfı (ADR-024); ikinci anahtar hashtext(kurum)
_LOCK = text("SELECT pg_advisory_xact_lock(CAST(:c AS integer), hashtext(CAST(:t AS text)))")
_RUN_COLUMNS = """id, assistant_id, status, draft, actor, total, done, passed, partial, failed, error,
                  created_at, started_at, finished_at, target, version, repeats, fingerprint,
                  base_for_run_id"""
# DG: denemelerinde hem geçen hem kalan soru (kilitli okumada sorgulanmaz: toplama FOR UPDATE ile kullanılamaz)
_UNSTABLE = """, (SELECT count(*) FROM (SELECT 1 FROM eval_results er
                                       WHERE er.tenant_id = eval_runs.tenant_id AND er.run_id = eval_runs.id
                                       GROUP BY er.position HAVING bool_or(er.passed) AND NOT bool_and(er.passed)) u
                 ) AS unstable"""
_CASE_COLUMNS = """id, question, expected, must_include, source, refuse, tag, expect_tools, forbid_tools, behavior,
                   max_steps, max_tokens, mocks"""


def agent_json(c: EvalCase) -> dict[str, Any]:
    """Ajan alanları (ADR-047) → JSON (tablo sütunları ve koşu anlık görüntüsü aynı biçim)."""
    return {"expect_tools": [{"tool": e.tool, "args": e.args, "min": e.min, "max": e.max} for e in c.expect_tools],
            "forbid_tools": list(c.forbid_tools), "behavior": c.behavior, "max_steps": c.max_steps,
            "max_tokens": c.max_tokens,
            "mocks": [{"tool": m.tool, "args": m.args, "response": m.response, "is_error": m.is_error}
                      for m in c.mocks]}


def agent_fields(d: Mapping[Any, Any]) -> dict[str, Any]:
    """Tablo satırı (`mappings()`) ya da koşu anlık görüntüsündeki senaryo (JSON) → ajan alanları."""
    expect: Iterable[dict[str, Any]] = d.get("expect_tools") or ()
    mocks: Iterable[dict[str, Any]] = d.get("mocks") or ()
    forbid: Iterable[str] = d.get("forbid_tools") or ()
    return {"expect_tools": tuple(ToolExpectation(e["tool"], dict(e.get("args") or {}), int(e.get("min", 1)),
                                                  e.get("max")) for e in expect),
            "forbid_tools": tuple(forbid), "behavior": d.get("behavior"),
            "max_steps": d.get("max_steps"), "max_tokens": d.get("max_tokens"),
            "mocks": tuple(MockSpec(m["tool"], m.get("response", ""), dict(m.get("args") or {}),
                                    bool(m.get("is_error"))) for m in mocks)}


def _run(r: Row[Any]) -> EvalRun:
    a = r.actor
    actor = RunActor(a["subject"], a["role"], tuple(a.get("groups", ())),
                     UUID(a["user_id"]) if a.get("user_id") else None)
    return EvalRun(r.id, r.assistant_id, RunStatus(r.status), r.draft, actor, r.total, r.done, r.passed, r.partial,
                   r.failed, r.error, r.created_at, r.started_at, r.finished_at, EvalTarget(r.target), r.version,
                   r.repeats, getattr(r, "unstable", 0) or 0, r.fingerprint, r.base_for_run_id)


class PgEvalStore:
    """`EvalStore` (ve sözleşmedeki `EvalRecords`): altın set, koşular, sonuçlar, kayıtlı araç şemaları."""

    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    # --- altın set ---
    async def cases(self, assistant_id: UUID) -> list[EvalCase]:
        rows = await self._s.execute(text(f"""
            SELECT {_CASE_COLUMNS} FROM eval_cases
             WHERE tenant_id = :t AND assistant_id = :a ORDER BY position"""), {"t": self._t, "a": assistant_id})
        return [EvalCase(r["question"], r["expected"], tuple(r["must_include"]), r["source"], r["refuse"], r["tag"],
                         r["id"], **agent_fields(r)) for r in rows.mappings()]

    async def replace_cases(self, assistant_id: UUID, cases: list[EvalCase]) -> None:
        """Set bütünüyle değişir (arayüz tabloyu düzenleyip kaydeder). Kimliği verilen satır korunur."""
        keep = [c.id for c in cases if c.id]
        await self._s.execute(text("""
            DELETE FROM eval_cases WHERE tenant_id = :t AND assistant_id = :a AND NOT (id = ANY(:keep))"""),
            {"t": self._t, "a": assistant_id, "keep": keep})
        for position, c in enumerate(cases):
            agent = agent_json(c)
            params = {"t": self._t, "a": assistant_id, "id": c.id, "p": position, "q": c.question, "e": c.expected,
                      "m": list(c.must_include), "s": c.source, "r": c.refuse, "g": c.tag,
                      "et": json.dumps(agent["expect_tools"], ensure_ascii=False), "ft": agent["forbid_tools"],
                      "b": c.behavior, "ms": c.max_steps, "mt": c.max_tokens,
                      "mk": json.dumps(agent["mocks"], ensure_ascii=False)}
            if c.id:
                result = await affected(self._s, text("""
                    UPDATE eval_cases SET position = :p, question = :q, expected = :e, must_include = :m,
                           source = :s, refuse = :r, tag = :g, expect_tools = CAST(:et AS jsonb),
                           forbid_tools = :ft, behavior = :b, max_steps = :ms, max_tokens = :mt,
                           mocks = CAST(:mk AS jsonb), updated_at = now()
                     WHERE tenant_id = :t AND assistant_id = :a AND id = :id"""), params)
                if result:
                    continue
            await self._s.execute(text("""
                INSERT INTO eval_cases (tenant_id, assistant_id, position, question, expected, must_include,
                                        source, refuse, tag, expect_tools, forbid_tools, behavior, max_steps,
                                        max_tokens, mocks)
                VALUES (:t, :a, :p, :q, :e, :m, :s, :r, :g, CAST(:et AS jsonb), :ft, :b, :ms, :mt,
                        CAST(:mk AS jsonb))"""), params)

    async def add_case(self, assistant_id: UUID, case: EvalCase, limit: int) -> list[EvalCase]:
        existing = await self.cases(assistant_id)
        if any(norm(c.question) == norm(case.question) for c in existing):
            raise AppError("eval_case_duplicate", 409, "Bu soru değerlendirme setinde zaten var")
        cases = clean_cases([*existing, replace(case, id=None)], limit)
        await self.replace_cases(assistant_id, cases)
        return await self.cases(assistant_id)

    async def assistant_ids(self) -> set[UUID]:
        rows = await self._s.execute(text("""
            SELECT assistant_id FROM eval_cases WHERE tenant_id = :t
            UNION SELECT assistant_id FROM eval_runs WHERE tenant_id = :t
            UNION SELECT assistant_id FROM assistant_mock_tools WHERE tenant_id = :t"""), {"t": self._t})
        return {r.assistant_id for r in rows}

    # --- koşular ---
    async def create_run(self, assistant_id: UUID, actor: RunActor, cases: list[EvalCase],
                         draft: dict[str, Any] | None, fingerprint: str | None = None,
                         target: EvalTarget = EvalTarget.DRAFT,
                         version: int | None = None, repeats: int = 1,
                         base_for_run_id: UUID | None = None) -> UUID:
        actor_json = {"subject": actor.subject, "role": actor.role, "groups": list(actor.groups),
                      "user_id": str(actor.user_id) if actor.user_id else None}
        snapshot = [{"id": str(c.id) if c.id else None, "question": c.question, "expected": c.expected,
                     "must_include": list(c.must_include), "source": c.source, "refuse": c.refuse, "tag": c.tag,
                     **agent_json(c)}
                    for c in cases]
        row = await self._s.execute(text("""
            INSERT INTO eval_runs (tenant_id, assistant_id, actor, total, cases, draft, fingerprint, target, version,
                                   repeats, base_for_run_id)
            VALUES (:t, :a, CAST(:actor AS jsonb), :n, CAST(:cases AS jsonb), CAST(:draft AS jsonb), :f, :tg, :v, :rp,
                    :base)
            RETURNING id"""),
            {"t": self._t, "a": assistant_id, "actor": json.dumps(actor_json), "n": len(cases) * repeats, "rp": repeats,
             "cases": json.dumps(snapshot, ensure_ascii=False),
             "draft": json.dumps(draft) if draft is not None else None, "f": fingerprint, "tg": target,
             "v": version, "base": base_for_run_id})
        return row.scalar_one()

    async def run_cases(self, run_id: UUID) -> list[EvalCase]:
        result = await self._s.execute(text("SELECT cases FROM eval_runs WHERE tenant_id = :t AND id = :id"),
                                       {"t": self._t, "id": run_id})
        raw: list[dict[str, Any]] = result.scalar_one_or_none() or []
        return [EvalCase(c["question"], c["expected"], tuple(c["must_include"]), c.get("source"), c["refuse"],
                         c.get("tag"), UUID(c["id"]) if c.get("id") else None, **agent_fields(c)) for c in raw]

    async def run(self, run_id: UUID, *, lock: bool = False) -> EvalRun | None:
        row = (await self._s.execute(text(
            f"SELECT {_RUN_COLUMNS}{'' if lock else _UNSTABLE} FROM eval_runs WHERE tenant_id = :t AND id = :id"
            + (" FOR UPDATE" if lock else "")),
            {"t": self._t, "id": run_id})).first()
        return _run(row) if row else None

    async def run_group(self, run_id: UUID, *, lock: bool = False) -> list[EvalRun]:
        rows = await self._s.execute(text(f"""
            SELECT {_RUN_COLUMNS} FROM eval_runs
             WHERE tenant_id = :t AND (id = :id OR base_for_run_id = :id OR id = (
                   SELECT base_for_run_id FROM eval_runs WHERE tenant_id = :t AND id = :id))
             ORDER BY id{' FOR UPDATE' if lock else ''}"""), {"t": self._t, "id": run_id})
        return sorted((_run(r) for r in rows), key=lambda r: r.base_for_run_id is not None)

    async def job_costs(self, assistant_id: UUID, limit: int) -> list[JobCost]:
        rows = await self._s.execute(text("""
            SELECT max(extract(epoch FROM r.finished_at - r.started_at) * 1000)::bigint AS wall_ms,
                   count(e.position) AS answers,
                   (avg(e.tokens) FILTER (WHERE e.tokens > 0))::float8 AS mean_tokens
              FROM eval_runs r LEFT JOIN eval_results e ON e.tenant_id = r.tenant_id AND e.run_id = r.id
             WHERE r.tenant_id = :t AND r.assistant_id = :a AND r.status = 'done'
             GROUP BY COALESCE(r.base_for_run_id, r.id)
             ORDER BY max(r.finished_at) DESC NULLS LAST LIMIT :n"""), {"t": self._t, "a": assistant_id, "n": limit})
        return [JobCost(r.wall_ms or 0, r.answers, r.mean_tokens) for r in rows]

    async def runs(self, assistant_id: UUID, limit: int) -> list[EvalRun]:
        rows = await self._s.execute(text(f"""
            SELECT {_RUN_COLUMNS}{_UNSTABLE} FROM eval_runs WHERE tenant_id = :t AND assistant_id = :a
             ORDER BY created_at DESC, base_for_run_id NULLS FIRST LIMIT :n"""),
                                     {"t": self._t, "a": assistant_id, "n": limit})
        return [_run(r) for r in rows]

    async def scored_runs(self, assistant_id: UUID, limit: int) -> list[EvalRun]:
        rows = await self._s.execute(text(f"""
            SELECT {_RUN_COLUMNS}{_UNSTABLE} FROM eval_runs
             WHERE tenant_id = :t AND assistant_id = :a AND status = 'done'
               AND draft IS NULL AND base_for_run_id IS NULL
             ORDER BY created_at DESC LIMIT :n"""), {"t": self._t, "a": assistant_id, "n": limit})
        return [_run(r) for r in rows]

    async def lock_starts(self) -> None:
        await self._s.execute(_LOCK, {"c": LOCK_CLASS, "t": str(self._t)})

    async def active_run(self, assistant_id: UUID) -> EvalRun | None:
        row = (await self._s.execute(text(f"""
            SELECT {_RUN_COLUMNS} FROM eval_runs
             WHERE tenant_id = :t AND assistant_id = :a AND status IN ('queued', 'running')
             ORDER BY created_at DESC, base_for_run_id NULLS FIRST LIMIT 1"""),
                                     {"t": self._t, "a": assistant_id})).first()
        return _run(row) if row else None

    async def runs_since(self, hours: int) -> int:
        return (await self._s.execute(text("""
            SELECT count(*) FROM eval_runs WHERE tenant_id = :t AND created_at > now() - make_interval(hours => :h)"""),
            {"t": self._t, "h": hours})).scalar_one()

    async def set_status(self, run_id: UUID, status: RunStatus, error: str | None = None) -> None:
        await self._s.execute(text("""
            UPDATE eval_runs SET status = :s, error = COALESCE(:e, error),
                   started_at = CASE WHEN :s = 'running' THEN COALESCE(started_at, now()) ELSE started_at END,
                   finished_at = CASE WHEN :s IN ('done', 'failed', 'cancelled') THEN now() ELSE finished_at END
             WHERE tenant_id = :t AND id = :id"""), {"t": self._t, "id": run_id, "s": status.value, "e": error})

    # --- sonuçlar ---
    async def results(self, run_id: UUID) -> list[CaseResult]:
        rows = await self._s.execute(text("""
            SELECT position, case_id, question, expected, refuse, answer, verdict, reason, must_include_ok,
                   source_ok, refuse_ok, passed, sources, duration_ms, tokens, steps, tools_ok, behavior_ok,
                   budget_ok, step_count, notes, attempt, problems
              FROM eval_results WHERE tenant_id = :t AND run_id = :r ORDER BY position, attempt"""),
            {"t": self._t, "r": run_id})
        return [CaseResult(r.position, r.case_id, r.question, r.expected, r.refuse, r.answer, Verdict(r.verdict),
                           r.reason, r.must_include_ok, r.source_ok, r.refuse_ok, r.passed, tuple(r.sources),
                           r.duration_ms, r.tokens, tuple(r.steps or ()), r.tools_ok, r.behavior_ok, r.budget_ok,
                           r.step_count, tuple(r.notes or ()), r.attempt, tuple(r.problems or ())) for r in rows]

    async def add_result(self, run_id: UUID, result: CaseResult) -> None:
        """Sonuç + koşu sayaçları aynı işlemde; aynı soru ikinci kez yazılmaz (işçi yeniden başlarsa)."""
        inserted = await affected(self._s, text("""
            INSERT INTO eval_results (tenant_id, run_id, position, case_id, question, expected, refuse, answer,
                                      verdict, reason, must_include_ok, source_ok, refuse_ok, passed, sources,
                                      duration_ms, tokens, steps, tools_ok, behavior_ok, budget_ok, step_count,
                                      notes, attempt, problems)
            VALUES (:t, :r, :p, :c, :q, :e, :rf, :ans, :v, :why, :mi, :so, :ro, :ok, CAST(:src AS jsonb), :ms, :tok,
                    CAST(:st AS jsonb), :tl, :bh, :bg, :sc, :nt, :at, :pr)
            ON CONFLICT DO NOTHING"""),
            {"t": self._t, "r": run_id, "p": result.position, "c": result.case_id, "q": result.question,
             "e": result.expected, "rf": result.refuse, "ans": result.answer, "v": result.verdict.value,
             "why": result.reason, "mi": result.must_include_ok, "so": result.source_ok, "ro": result.refuse_ok,
             "ok": result.passed, "src": json.dumps(list(result.sources)), "ms": result.duration_ms,
             "tok": result.tokens, "st": json.dumps(list(result.steps), ensure_ascii=False), "tl": result.tools_ok,
             "bh": result.behavior_ok, "bg": result.budget_ok, "sc": result.step_count, "nt": list(result.notes),
             "at": result.attempt, "pr": list(result.problems)})
        if not inserted:
            return
        await self._s.execute(text("""
            UPDATE eval_runs SET done = done + 1,
                   passed = passed + CASE WHEN :ok THEN 1 ELSE 0 END,
                   partial = partial + CASE WHEN NOT :ok AND :v = 'partial' THEN 1 ELSE 0 END,
                   failed = failed + CASE WHEN NOT :ok AND :v <> 'partial' THEN 1 ELSE 0 END
             WHERE tenant_id = :t AND id = :r"""),
            {"t": self._t, "r": run_id, "ok": result.passed, "v": result.verdict.value})

    async def latest_done_matching(self, assistant_id: UUID, fingerprint: str) -> EvalRun | None:
        row = (await self._s.execute(text(f"""
            SELECT {_RUN_COLUMNS}{_UNSTABLE} FROM eval_runs
             WHERE tenant_id = :t AND assistant_id = :a AND status = 'done' AND fingerprint = :f
             ORDER BY finished_at DESC NULLS LAST LIMIT 1"""),
            {"t": self._t, "a": assistant_id, "f": fingerprint})).first()
        return _run(row) if row else None

    async def latest_done(self, assistant_id: UUID) -> LastEval | None:
        """Son biten değerlendirme: skor (geçen / toplam) ve hangi taslakla koştuğu (yayın kuralları, ADR-043).
        Yan yana koşunun taban kolu sayılmaz: kapı formdaki ayarın sonucuna bakar."""
        row = (await self._s.execute(text("""
            SELECT total, passed, fingerprint, finished_at FROM eval_runs
             WHERE tenant_id = :t AND assistant_id = :a AND status = 'done' AND base_for_run_id IS NULL
             ORDER BY finished_at DESC NULLS LAST LIMIT 1"""), {"t": self._t, "a": assistant_id})).first()
        if row is None:
            return None
        return LastEval(round(100 * row.passed / row.total) if row.total else 0, row.fingerprint, row.finished_at)

    # --- kayıtlı araç şemaları (ADR-047) ---
    async def mock_tools(self, assistant_id: UUID) -> list[dict[str, Any]]:
        rows = await self._s.execute(text("""
            SELECT connection, tool, description, input_schema, recorded_at FROM assistant_mock_tools
             WHERE tenant_id = :t AND assistant_id = :a ORDER BY connection, tool"""),
            {"t": self._t, "a": assistant_id})
        return [{"connection": r.connection, "tool": r.tool, "description": r.description,
                 "input_schema": r.input_schema, "recorded_at": r.recorded_at} for r in rows]

    async def save_mock_tools(self, assistant_id: UUID, tools: list[dict[str, Any]]) -> None:
        for t in tools:
            await self._s.execute(text("""
                INSERT INTO assistant_mock_tools (tenant_id, assistant_id, connection, tool, description, input_schema)
                VALUES (:t, :a, :c, :n, :d, CAST(:s AS jsonb))
                ON CONFLICT (tenant_id, assistant_id, connection, tool)
                DO UPDATE SET description = EXCLUDED.description, input_schema = EXCLUDED.input_schema,
                              recorded_at = now()"""),
                {"t": self._t, "a": assistant_id, "c": t["connection"], "n": t["tool"],
                 "d": t.get("description") or "", "s": json.dumps(t.get("input_schema") or {"type": "object"})})
