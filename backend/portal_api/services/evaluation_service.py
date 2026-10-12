"""Asistan değerlendirmesi (ADR-024): müşterinin altın seti ve arka planda koşu.

EvaluationService web isteğinde (set yönetimi, koşu başlatma, sonuç okuma); EvalRunner işçide (soru soru
asistanı çağırır, yargıca sorar, kesin kontrolleri uygular, sonucu hemen yazar — işçi yeniden başlarsa
kaldığı yerden devam eder). Asistan çağrısı ve yargıç ChatService üzerinden: harcama kiracının takımına
(ADR-009), dakikalık asistan sınırı ortak. Sorular, cevaplar ve gerekçeler loglanmaz (ANAYASA §7.7).
"""
from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from uuid import UUID

from hisar_core.assistants import Definition, fingerprint
from hisar_core.errors import AppError
from hisar_core.identity import Actor, Principal, Role
from hisar_core.limits import Limit
from portal_api.domain.chat import ChatMessage, ChatStep
from portal_api.domain.evaluation import (
    ACTIVE,
    JUDGE_SYSTEM,
    SUGGEST_MIN_CHARS,
    SUGGEST_MODEL,
    SUGGEST_SYSTEM,
    TARGETS,
    AgentRules,
    CaseResult,
    EvalCase,
    EvalRun,
    RunActor,
    RunStatus,
    Verdict,
    agent_checks,
    checks,
    clean_cases,
    judge_prompt,
    parse_judgement,
    parse_suggestions,
    passed,
    spread,
    suggest_prompt,
    suggest_record,
)
from portal_api.ports import CaseImporter, EvalQueue, TenantDirectory, TenantScope
from portal_api.services.chat_service import ChatService

log = logging.getLogger("hisar.eval")

RUN_HISTORY = 20
RATE_RETRY_S = 15.0
RATE_RETRIES = 8
# Bu hatalar her soruda tekrarlanır: koşu durur (asistan silindi, kurum askıda, taslak geçersiz)
_FATAL = {"not_found", "tenant_not_active", "forbidden", "validation_error", "tool_limit_reached",
          "collection_not_found", "invalid_api_key"}


@dataclass(frozen=True)
class RunDetail:
    run: EvalRun
    results: list[CaseResult]


@dataclass(frozen=True)
class Recording:
    """Kayıt sonucu (ADR-047): önerilen senaryo (kaydedilmedi), cevap, adımlar."""
    case: EvalCase
    answer: str
    steps: tuple[ChatStep, ...]
    truncated: bool


def agent_rules(limits) -> AgentRules:
    return AgentRules(limits[Limit.EVAL_MOCKS_PER_CASE], limits[Limit.EVAL_MOCK_BYTES_PER_CASE],
                      limits[Limit.EVAL_PATTERN_MAX_CHARS])


def step_json(s: ChatStep) -> dict:
    """Sonuçta saklanan adım (müşteri verisi, RLS): araç, argüman, sonuç işaretleri; kod çıktısı yok."""
    return {"tool": s.tool, "arguments": s.arguments, "ok": s.ok, **({"error": s.error} if s.error else {}),
            **({"pending": True} if s.pending else {}), **({"message": s.message} if s.message else {}),
            **({"count": s.count} if s.count is not None else {}), **({"empty": True} if s.empty else {}),
            **({"dry_run": True} if s.dry_run else {}),
            **({"steps": [step_json(c) for c in s.children]} if s.children else {})}


class EvaluationService:
    def __init__(self, scope: TenantScope, queue: EvalQueue, importer: CaseImporter, chat: ChatService | None = None,
                 suggest_batch: int = 5) -> None:
        self._scope, self._queue, self._importer = scope, queue, importer
        self._chat, self._suggest_batch = chat, suggest_batch

    async def cases(self, actor: Principal, assistant_id: UUID) -> list[EvalCase]:
        actor.require_role(Role.OWNER, Role.ADMIN)
        async with self._scope(actor.tenant_id) as uow:
            await _assistant(uow, assistant_id)
            return await uow.evals.cases(assistant_id)

    async def replace_cases(self, actor: Principal, assistant_id: UUID, raw: list[EvalCase]) -> list[EvalCase]:
        actor.require_role(Role.OWNER, Role.ADMIN)
        async with self._scope(actor.tenant_id) as uow:
            await _assistant(uow, assistant_id)
            limits = await uow.effective_limits()
            cases = clean_cases(raw, limits[Limit.EVAL_CASES_PER_ASSISTANT], rules=agent_rules(limits))
            await uow.evals.replace_cases(assistant_id, cases)
            await uow.audit.append("assistant.eval_set_saved", resource=str(assistant_id), actor_type="user",
                                   detail={"by": actor.subject, "cases": len(cases)})
            return await uow.evals.cases(assistant_id)

    async def import_cases(self, actor: Principal, assistant_id: UUID, filename: str, data: bytes) -> list[EvalCase]:
        """Dosyayı okur (biçim ve başlık denetimi), KAYDETMEZ: satırlar düzenleyiciye eklenir; satır kuralları
        düzenleyicide satırın yanında gösterilir, kayıtta burada yeniden denetlenir (replace_cases)."""
        actor.require_role(Role.OWNER, Role.ADMIN)
        async with self._scope(actor.tenant_id) as uow:
            await _assistant(uow, assistant_id)
        return self._importer.parse(filename, data)

    async def suggest(self, actor: Principal, assistant_id: UUID, existing: list[str]) -> list[EvalCase]:
        """Bağlı koleksiyonlardaki pasajlardan aday sorular (model üretir, KAYDETMEZ). `existing`: düzenleyicide
        henüz kaydedilmemiş sorular da elensin diye. Harcama kiracının portal anahtarına."""
        actor.require_role(Role.OWNER, Role.ADMIN)
        assert self._chat is not None
        async with self._scope(actor.tenant_id) as uow:
            assistant = await uow.assistants.get(assistant_id)
            if assistant is None:
                raise AppError("not_found", 404, "Asistan bulunamadı")
            saved = [c.question for c in await uow.evals.cases(assistant_id)]
            pool = await uow.evals.passages(list(assistant.collection_ids), SUGGEST_MIN_CHARS,
                                            self._suggest_batch * 6) if assistant.collection_ids else []
        passages = spread(pool, self._suggest_batch)
        if not passages:
            raise AppError("eval_no_documents", 422, "Asistana bağlı koleksiyonda hazır doküman yok")
        for _ in range(2):                    # okunamayan cevap bir kez yeniden istenir
            raw = await self._chat.complete(actor, SUGGEST_MODEL, SUGGEST_SYSTEM, suggest_prompt(passages), 0.3)
            suggestions = parse_suggestions(raw, passages, [*saved, *existing])
            if suggestions:
                return suggestions
        raise AppError("eval_suggestion_failed", 502, "Öneri üretilemedi; tekrar dene")

    async def start(self, actor: Principal, assistant_id: UUID,
                    draft: tuple[Definition, list[UUID]] | None = None, target: str = "draft") -> EvalRun:
        """Kaydedilmiş asistanı ya da formdaki kaydedilmemiş ayarları (taslak) değerlendirir; `target` test /
        production o ortamın sürümünü (ADR-047)."""
        actor.require_role(Role.OWNER, Role.ADMIN)
        if target not in TARGETS:
            raise AppError("validation_error", 422, "Hedef: draft, test ya da production")
        async with self._scope(actor.tenant_id) as uow:
            assistant = await _assistant(uow, assistant_id)
            version = None
            if target != "draft":
                draft = None
                version = assistant.test_version if target == "test" else assistant.published_version
                if version is None:
                    raise AppError("environment_empty", 409,
                                   "Bu ortamda sürüm yok; önce " + ("teste yayınla" if target == "test" else "yayınla"))
            cases = await uow.evals.cases(assistant_id)
            if not cases:
                raise AppError("eval_set_empty", 422, "Önce değerlendirme setine soru ekle")
            if await uow.evals.active_run(assistant_id):
                raise AppError("eval_run_active", 409, "Bu asistan için bir değerlendirme zaten sürüyor")
            if await uow.evals.runs_since(24) >= (await uow.effective_limits())[Limit.EVAL_RUNS_PER_DAY]:
                raise AppError("eval_run_limit_reached", 429, "Günlük değerlendirme sınırı doldu")
            snapshot = None if draft is None else {"definition": draft[0].to_dict(),
                                                   "collection_ids": [str(c) for c in draft[1]]}
            run_actor = RunActor(actor.subject, actor.role.value if actor.role else "", actor.groups)
            # Hangi taslakla koştu (yayın kuralları, ADR-043): formdaki taslak ya da kayıtlı taslak
            print_ = fingerprint(draft[0], draft[1]) if draft is not None else assistant.draft_fingerprint
            if version is not None:               # ortam sürümüyle koştu: kurallar o sürümle karşılaştırır
                found = await uow.assistants.version(assistant_id, version)
                print_ = found.fingerprint if found else print_
            run_id = await uow.evals.create_run(assistant_id, run_actor, cases, snapshot, print_, target, version)
            await uow.audit.append("assistant.eval_started", resource=str(assistant_id), actor_type="user",
                                   detail={"by": actor.subject, "run_id": str(run_id), "cases": len(cases),
                                           "draft": draft is not None, "target": target})
            run = await uow.evals.run(run_id)
        try:
            await self._queue.enqueue(actor.tenant_id, run_id)
        except AppError:
            async with self._scope(actor.tenant_id) as uow:
                await uow.evals.set_status(run_id, RunStatus.FAILED, "queue_unavailable")
            raise
        assert run is not None
        return run

    async def record(self, actor: Principal, assistant_id: UUID, question: str) -> Recording:
        """Kayıt (ADR-047): soru kayıtlı taslakla bir kez çalışır; bağlı sistem okumaları canlı, yazma kuru.
        Okunan yanıtlar senaryo önerisi olur (KAYDEDİLMEZ); araç şemaları değerlendirme için saklanır."""
        actor.require_role(Role.OWNER, Role.ADMIN)
        assert self._chat is not None
        question = " ".join(question.split())[:2000]
        if not question:
            raise AppError("validation_error", 422, "Soru boş olamaz")
        async with self._scope(actor.tenant_id) as uow:
            await _assistant(uow, assistant_id)
            limits = await uow.effective_limits()
        reply = await self._chat.ask_assistant(actor, assistant_id, [ChatMessage("user", question)],
                                               evaluation=True, record=True)
        tokens = (reply.usage.prompt_tokens + reply.usage.completion_tokens) if reply.usage else None
        case, tools, truncated = suggest_record(question, reply.recorded, [step_json(s) for s in reply.steps],
                                                tokens, agent_rules(limits))
        async with self._scope(actor.tenant_id) as uow:
            await uow.evals.save_mock_tools(assistant_id, tools)
            await uow.audit.append("assistant.eval_recorded", resource=str(assistant_id), actor_type="user",
                                   detail={"by": actor.subject, "calls": len(reply.recorded)})
        return Recording(case, reply.answer, reply.steps, truncated)

    async def mock_tools(self, actor: Principal, assistant_id: UUID) -> list[dict]:
        actor.require_role(Role.OWNER, Role.ADMIN)
        async with self._scope(actor.tenant_id) as uow:
            await _assistant(uow, assistant_id)
            return await uow.evals.mock_tools(assistant_id)

    async def runs(self, actor: Principal, assistant_id: UUID) -> list[EvalRun]:
        actor.require_role(Role.OWNER, Role.ADMIN)
        async with self._scope(actor.tenant_id) as uow:
            await _assistant(uow, assistant_id)
            return await uow.evals.runs(assistant_id, RUN_HISTORY)

    async def detail(self, actor: Principal, assistant_id: UUID, run_id: UUID) -> RunDetail:
        actor.require_role(Role.OWNER, Role.ADMIN)
        async with self._scope(actor.tenant_id) as uow:
            run = await uow.evals.run(run_id)
            if run is None or run.assistant_id != assistant_id:
                raise AppError("not_found", 404, "Değerlendirme bulunamadı")
            return RunDetail(run, await uow.evals.results(run_id))

    async def cancel(self, actor: Principal, assistant_id: UUID, run_id: UUID) -> EvalRun:
        actor.require_role(Role.OWNER, Role.ADMIN)
        async with self._scope(actor.tenant_id) as uow:
            run = await uow.evals.run(run_id, lock=True)
            if run is None or run.assistant_id != assistant_id:
                raise AppError("not_found", 404, "Değerlendirme bulunamadı")
            if run.status in ACTIVE:
                await uow.evals.set_status(run_id, RunStatus.CANCELLED)
            updated = await uow.evals.run(run_id)
        assert updated is not None
        return updated


async def _assistant(uow, assistant_id: UUID):
    assistant = await uow.assistants.get(assistant_id)
    if assistant is None:
        raise AppError("not_found", 404, "Asistan bulunamadı")
    return assistant


class EvalRunner:
    """İşçide tek koşu. Her soru ayrı işlemde yazılır; iptal soru aralarında denetlenir."""

    def __init__(self, scope: TenantScope, chat: ChatService,
                 sleep: Callable[[float], Awaitable[None]] = asyncio.sleep) -> None:
        self._scope, self._chat, self._sleep = scope, chat, sleep

    async def execute(self, tenant_id: UUID, run_id: UUID) -> RunStatus:
        async with self._scope(tenant_id) as uow:
            run = await uow.evals.run(run_id, lock=True)
            if run is None or run.status not in ACTIVE:
                return run.status if run else RunStatus.FAILED
            await uow.evals.set_status(run_id, RunStatus.RUNNING)
            cases = await uow.evals.run_cases(run_id)
            done = {r.position for r in await uow.evals.results(run_id)}
        actor = Principal(tenant_id, Actor.USER, run.actor.subject, Role(run.actor.role) if run.actor.role else None,
                          run.actor.groups)
        draft = None
        if run.draft:
            draft = (Definition.from_dict(run.draft["definition"]), [UUID(c) for c in run.draft["collection_ids"]])
        async with self._scope(tenant_id) as uow:
            tools = [{k: t[k] for k in ("connection", "tool", "description", "input_schema")}
                     for t in await uow.evals.mock_tools(run.assistant_id)]
        try:
            for position, case in enumerate(cases):
                if position in done:
                    continue
                if await self._status(tenant_id, run_id) is RunStatus.CANCELLED:
                    return RunStatus.CANCELLED
                result = await self._evaluate(actor, run.assistant_id, draft, position, case, run.version, tools)
                async with self._scope(tenant_id) as uow:
                    await uow.evals.add_result(run_id, result)
        except AppError as exc:
            log.warning("eval.run_failed", extra={"run_id": str(run_id), "code": exc.code})
            await self._finish(tenant_id, run_id, RunStatus.FAILED, exc.code)
            return RunStatus.FAILED
        await self._finish(tenant_id, run_id, RunStatus.DONE)
        return RunStatus.DONE

    async def _evaluate(self, actor: Principal, assistant_id: UUID, draft, position: int,
                        case: EvalCase, version: int | None = None, tools: list[dict] | None = None) -> CaseResult:
        started = time.monotonic()
        # Bağlı sistem yanıtları kayıttan (ADR-047): koşu dış sisteme gitmez
        eval_data = {"tools": tools or [],
                     "mocks": [{"tool": m.tool, "args": m.args or None, "response": m.response, "is_error": m.is_error}
                               for m in case.mocks]}
        try:
            reply = await self._retrying(lambda: self._chat.ask_assistant(
                actor, assistant_id, [ChatMessage("user", case.question)], draft, evaluation=True, version=version,
                eval_data=eval_data))
        except AppError as exc:
            if exc.code in _FATAL:
                raise
            return _error_result(position, case, f"Asistan cevap veremedi ({exc.code})")
        sources = [{"n": s.n, "filename": s.filename, "heading_path": list(s.heading_path), "page_from": s.page_from}
                   for s in reply.sources]
        tokens = (reply.usage.prompt_tokens + reply.usage.completion_tokens) if reply.usage else None
        duration = round((time.monotonic() - started) * 1000)
        steps = [step_json(s) for s in reply.steps]
        agent = agent_checks(case, steps, reply.answer, tokens) if case.agentic or case.mocks else None
        c = checks(case, reply.answer, sources)
        if case.judged:
            verdict, reason = await self._judge(actor, case, reply.answer)
        else:   # yalnızca ajan beklentisi: yargıç yok, karar ajan kontrollerinden
            ok = agent is not None and False not in (agent.tools_ok, agent.behavior_ok, agent.budget_ok)
            verdict, reason = (Verdict.CORRECT if ok else Verdict.INCORRECT), "Ajan kontrolleri"
        notes = (*c.notes, *(agent.notes if agent else ()))
        reason = " ".join(filter(None, [reason, *(f"({n})" for n in notes)]))
        return CaseResult(position, case.id, case.question, case.expected, case.refuse, reply.answer, verdict,
                          reason, c.must_include_ok, c.source_ok, c.refuse_ok, passed(verdict, c, case.refuse, agent),
                          tuple(sources), duration, tokens, tuple(steps),
                          agent.tools_ok if agent else None, agent.behavior_ok if agent else None,
                          agent.budget_ok if agent else None, agent.step_count if agent else len(steps),
                          tuple(notes))

    async def _judge(self, actor: Principal, case: EvalCase, answer: str) -> tuple[Verdict, str]:
        for _ in range(2):                     # okunamayan yargıç cevabı bir kez yeniden sorulur
            try:
                raw = await self._retrying(lambda: self._chat.judge(actor, JUDGE_SYSTEM, judge_prompt(case, answer)))
            except AppError as exc:
                if exc.code in _FATAL:
                    raise
                return Verdict.ERROR, f"Yargıç cevap veremedi ({exc.code})"
            parsed = parse_judgement(raw)
            if parsed:
                return parsed
        return Verdict.ERROR, "Yargıç cevabı okunamadı"

    async def _retrying(self, call):
        """Dakikalık asistan sınırı (portal sohbetiyle ortak) dolarsa bekleyip yeniden dener."""
        for attempt in range(RATE_RETRIES + 1):
            try:
                return await call()
            except AppError as exc:
                if exc.code != "rate_limited" or attempt == RATE_RETRIES:
                    raise
                await self._sleep(RATE_RETRY_S)
        raise AssertionError("ulaşılamaz")

    async def _status(self, tenant_id: UUID, run_id: UUID) -> RunStatus | None:
        async with self._scope(tenant_id) as uow:
            run = await uow.evals.run(run_id)
        return run.status if run else None

    async def _finish(self, tenant_id: UUID, run_id: UUID, status: RunStatus, error: str | None = None) -> None:
        async with self._scope(tenant_id) as uow:
            run = await uow.evals.run(run_id, lock=True)
            if run and run.status in ACTIVE:                 # iptal edildiyse iptal kalır
                await uow.evals.set_status(run_id, status, error)


class EvalRecovery:
    """Kuyruktan düşmüş koşuları geri koyar (Redis yeniden başladı, işçi çöktü): kuyrukta ya da çalışır
    görünen her koşu aynı iş kimliğiyle yeniden kuyruğa atılır — Arq aynı kimlikli iş varsa yenisini
    oluşturmaz, çalıştırıcı yazılmış soruları atlar. Kiracı kiracı, her biri kendi RLS bağlamında."""

    def __init__(self, directory: TenantDirectory, scope: TenantScope, queue: EvalQueue) -> None:
        self._directory, self._scope, self._queue = directory, scope, queue

    async def run(self) -> int:
        requeued = 0
        for tenant_id in await self._directory.tenant_ids():
            async with self._scope(tenant_id) as uow:
                runs = await uow.evals.active_runs()
            for run in runs:
                try:
                    await self._queue.enqueue(tenant_id, run.id)
                    requeued += 1
                except AppError:
                    log.warning("eval.requeue_deferred", extra={"run_id": str(run.id)})
        return requeued


def _error_result(position: int, case: EvalCase, reason: str) -> CaseResult:
    return CaseResult(position, case.id, case.question, case.expected, case.refuse, "", Verdict.ERROR, reason,
                      None, None, None, False)
