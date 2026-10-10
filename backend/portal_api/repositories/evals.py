from __future__ import annotations

import json
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from portal_api.domain.evaluation import CaseResult, EvalCase, EvalRun, Passage, RunActor, RunStatus, Verdict
from portal_api.domain.publish import LastEval

_RUN_COLUMNS = """id, assistant_id, status, draft, actor, total, done, passed, partial, failed, error,
                  created_at, started_at, finished_at"""


def _run(r) -> EvalRun:
    a = r.actor
    actor = RunActor(a["subject"], a["role"], tuple(a.get("groups", ())),
                     UUID(a["user_id"]) if a.get("user_id") else None)
    return EvalRun(r.id, r.assistant_id, RunStatus(r.status), r.draft, actor, r.total, r.done, r.passed, r.partial,
                   r.failed, r.error, r.created_at, r.started_at, r.finished_at)


class PgEvalRepository:
    """Altın set, koşular, sonuçlar (göç 0015): RLS + her sorguda açık tenant_id (kural 1)."""

    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._s, self._t = session, tenant_id

    # --- altın set ---
    async def cases(self, assistant_id: UUID) -> list[EvalCase]:
        rows = await self._s.execute(text("""
            SELECT id, question, expected, must_include, source, refuse, tag FROM eval_cases
             WHERE tenant_id = :t AND assistant_id = :a ORDER BY position"""), {"t": self._t, "a": assistant_id})
        return [EvalCase(r.question, r.expected, tuple(r.must_include), r.source, r.refuse, r.tag, r.id) for r in rows]

    async def replace_cases(self, assistant_id: UUID, cases: list[EvalCase]) -> None:
        """Set bütünüyle değişir (arayüz tabloyu düzenleyip kaydeder). Kimliği verilen satır korunur."""
        keep = [c.id for c in cases if c.id]
        await self._s.execute(text("""
            DELETE FROM eval_cases WHERE tenant_id = :t AND assistant_id = :a AND NOT (id = ANY(:keep))"""),
            {"t": self._t, "a": assistant_id, "keep": keep})
        for position, c in enumerate(cases):
            params = {"t": self._t, "a": assistant_id, "id": c.id, "p": position, "q": c.question, "e": c.expected,
                      "m": list(c.must_include), "s": c.source, "r": c.refuse, "g": c.tag}
            if c.id:
                result = await self._s.execute(text("""
                    UPDATE eval_cases SET position = :p, question = :q, expected = :e, must_include = :m,
                           source = :s, refuse = :r, tag = :g, updated_at = now()
                     WHERE tenant_id = :t AND assistant_id = :a AND id = :id"""), params)
                if result.rowcount:
                    continue
            await self._s.execute(text("""
                INSERT INTO eval_cases (tenant_id, assistant_id, position, question, expected, must_include,
                                        source, refuse, tag)
                VALUES (:t, :a, :p, :q, :e, :m, :s, :r, :g)"""), params)

    # --- koşular ---
    async def create_run(self, assistant_id: UUID, actor: RunActor, cases: list[EvalCase],
                         draft: dict | None, fingerprint: str | None = None) -> UUID:
        actor_json = {"subject": actor.subject, "role": actor.role, "groups": list(actor.groups),
                      "user_id": str(actor.user_id) if actor.user_id else None}
        snapshot = [{"id": str(c.id) if c.id else None, "question": c.question, "expected": c.expected,
                     "must_include": list(c.must_include), "source": c.source, "refuse": c.refuse, "tag": c.tag}
                    for c in cases]
        row = await self._s.execute(text("""
            INSERT INTO eval_runs (tenant_id, assistant_id, actor, total, cases, draft, fingerprint)
            VALUES (:t, :a, CAST(:actor AS jsonb), :n, CAST(:cases AS jsonb), CAST(:draft AS jsonb), :f)
            RETURNING id"""),
            {"t": self._t, "a": assistant_id, "actor": json.dumps(actor_json), "n": len(cases),
             "cases": json.dumps(snapshot, ensure_ascii=False),
             "draft": json.dumps(draft) if draft is not None else None, "f": fingerprint})
        return row.scalar_one()

    async def run_cases(self, run_id: UUID) -> list[EvalCase]:
        raw = (await self._s.execute(text("SELECT cases FROM eval_runs WHERE tenant_id = :t AND id = :id"),
                                     {"t": self._t, "id": run_id})).scalar_one_or_none() or []
        return [EvalCase(c["question"], c["expected"], tuple(c["must_include"]), c.get("source"), c["refuse"],
                         c.get("tag"), UUID(c["id"]) if c.get("id") else None) for c in raw]

    async def run(self, run_id: UUID, *, lock: bool = False) -> EvalRun | None:
        row = (await self._s.execute(text(
            f"SELECT {_RUN_COLUMNS} FROM eval_runs WHERE tenant_id = :t AND id = :id"
            + (" FOR UPDATE" if lock else "")),
            {"t": self._t, "id": run_id})).first()
        return _run(row) if row else None

    async def runs(self, assistant_id: UUID, limit: int) -> list[EvalRun]:
        rows = await self._s.execute(text(f"""
            SELECT {_RUN_COLUMNS} FROM eval_runs WHERE tenant_id = :t AND assistant_id = :a
             ORDER BY created_at DESC LIMIT :n"""), {"t": self._t, "a": assistant_id, "n": limit})
        return [_run(r) for r in rows]

    async def active_run(self, assistant_id: UUID) -> EvalRun | None:
        row = (await self._s.execute(text(f"""
            SELECT {_RUN_COLUMNS} FROM eval_runs
             WHERE tenant_id = :t AND assistant_id = :a AND status IN ('queued', 'running')
             ORDER BY created_at DESC LIMIT 1"""), {"t": self._t, "a": assistant_id})).first()
        return _run(row) if row else None

    async def passages(self, collection_ids: list[UUID], min_chars: int, limit: int) -> list[Passage]:
        rows = await self._s.execute(text("""
            SELECT ch.document_id, d.filename, ch.heading_path, ch.content FROM chunks ch
              JOIN documents d ON d.tenant_id = ch.tenant_id AND d.id = ch.document_id AND d.status = 'ready'
             WHERE ch.tenant_id = :t AND ch.collection_id = ANY(:c) AND ch.is_active
               AND char_length(ch.content) >= :m AND ch.content NOT LIKE '| %' AND ch.content NOT LIKE 'Dipnot: %'
             ORDER BY random() LIMIT :n"""), {"t": self._t, "c": collection_ids, "m": min_chars, "n": limit})
        return [Passage(r.document_id, r.filename, tuple(r.heading_path or ()), r.content) for r in rows]

    async def active_runs(self) -> list[EvalRun]:
        rows = await self._s.execute(text(f"""
            SELECT {_RUN_COLUMNS} FROM eval_runs WHERE tenant_id = :t AND status IN ('queued', 'running')
             ORDER BY created_at"""), {"t": self._t})
        return [_run(r) for r in rows]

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
                   source_ok, refuse_ok, passed, sources, duration_ms, tokens
              FROM eval_results WHERE tenant_id = :t AND run_id = :r ORDER BY position"""),
            {"t": self._t, "r": run_id})
        return [CaseResult(r.position, r.case_id, r.question, r.expected, r.refuse, r.answer, Verdict(r.verdict),
                           r.reason, r.must_include_ok, r.source_ok, r.refuse_ok, r.passed, tuple(r.sources),
                           r.duration_ms, r.tokens) for r in rows]

    async def add_result(self, run_id: UUID, r: CaseResult) -> None:
        """Sonuç + koşu sayaçları aynı işlemde; aynı soru ikinci kez yazılmaz (işçi yeniden başlarsa)."""
        inserted = await self._s.execute(text("""
            INSERT INTO eval_results (tenant_id, run_id, position, case_id, question, expected, refuse, answer,
                                      verdict, reason, must_include_ok, source_ok, refuse_ok, passed, sources,
                                      duration_ms, tokens)
            VALUES (:t, :r, :p, :c, :q, :e, :rf, :ans, :v, :why, :mi, :so, :ro, :ok, CAST(:src AS jsonb), :ms, :tok)
            ON CONFLICT DO NOTHING"""),
            {"t": self._t, "r": run_id, "p": r.position, "c": r.case_id, "q": r.question, "e": r.expected,
             "rf": r.refuse, "ans": r.answer, "v": r.verdict.value, "why": r.reason, "mi": r.must_include_ok,
             "so": r.source_ok, "ro": r.refuse_ok, "ok": r.passed, "src": json.dumps(list(r.sources)),
             "ms": r.duration_ms, "tok": r.tokens})
        if not inserted.rowcount:
            return
        await self._s.execute(text("""
            UPDATE eval_runs SET done = done + 1,
                   passed = passed + CASE WHEN :ok THEN 1 ELSE 0 END,
                   partial = partial + CASE WHEN NOT :ok AND :v = 'partial' THEN 1 ELSE 0 END,
                   failed = failed + CASE WHEN NOT :ok AND :v <> 'partial' THEN 1 ELSE 0 END
             WHERE tenant_id = :t AND id = :r"""), {"t": self._t, "r": run_id, "ok": r.passed, "v": r.verdict.value})

    async def latest_done(self, assistant_id: UUID) -> LastEval | None:
        """Son biten değerlendirme: skor (geçen / toplam) ve hangi taslakla koştuğu (yayın kuralları, ADR-043)."""
        row = (await self._s.execute(text("""
            SELECT total, passed, fingerprint, finished_at FROM eval_runs
             WHERE tenant_id = :t AND assistant_id = :a AND status = 'done'
             ORDER BY finished_at DESC NULLS LAST LIMIT 1"""), {"t": self._t, "a": assistant_id})).first()
        if row is None:
            return None
        return LastEval(round(100 * row.passed / row.total) if row.total else 0, row.fingerprint, row.finished_at)
