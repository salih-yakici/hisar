"""Asistan değerlendirmesi (ADR-024, ADR-047): müşterinin altın seti, koşu başlatma, kayıt, okuma.

Web isteğinde çalışır; koşuyu işçideki `EvalRunner` yürütür. Asistan çağrısı ve yargıç `AssistantProbe` üzerinden
(harcama kiracının takımına, dakikalık asistan sınırı ortak). Sorular, cevaplar ve gerekçeler loglanmaz
(ANAYASA §7.7).
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.identity import Principal
from hisar_core.jobs import Job
from hisar_core.limits import Limit
from hisar_core.permissions import Perm
from hisar_core.resource_access import Level
from modules.evaluation.contract import (
    ACTIVE,
    EVAL_QUEUE,
    EVAL_WORKFLOW,
    TARGETS,
    AssistantProbe,
    Comparison,
    EvalAssistant,
    EvalCase,
    EvalRun,
    EvalTarget,
    Recording,
    RunActor,
    RunDetail,
    RunStatus,
)
from modules.evaluation.domain.cases import AgentRules, clean_cases
from modules.evaluation.domain.comparison import Arm, compare
from modules.evaluation.domain.suggest import (
    SUGGEST_FLOOR_CHARS,
    SUGGEST_MIN_CHARS,
    SUGGEST_ROLE,
    SUGGEST_SYSTEM,
    Passage,
    parse_suggestions,
    spread,
    suggest_prompt,
    suggest_record,
)
from modules.evaluation.ports import CaseImporter, EvalScope, EvalUnit
from modules.knowledge.contract import Library
from modules.studio.contract import Definition, fingerprint, require_guard_off_allowed, require_level

RUN_HISTORY = 20


def agent_rules(limits: Mapping[Limit, int]) -> AgentRules:
    return AgentRules(limits[Limit.EVAL_MOCKS_PER_CASE], limits[Limit.EVAL_MOCK_BYTES_PER_CASE],
                      limits[Limit.EVAL_PATTERN_MAX_CHARS])


def eval_job(app: str, tenant_id: UUID, run_id: UUID) -> Job:
    """Değerlendirme koşusu: kiracı başına bölümlü, indekslemeden ayrı kuyruk. `app`: işi yürüten süreç."""
    return Job(app, EVAL_QUEUE, EVAL_WORKFLOW, f"eval:{run_id}", (tenant_id, run_id), partition=str(tenant_id))


class EvaluationService:
    """`Evaluations` sözleşmesinin uygulaması."""

    def __init__(self, scope: EvalScope, importer: CaseImporter, probe: AssistantProbe, library: Library,
                 job_app: str, suggest_batch: int = 5) -> None:
        self._scope, self._importer, self._probe, self._library = scope, importer, probe, library
        self._job_app, self._suggest_batch = job_app, suggest_batch

    async def cases(self, actor: Principal, assistant_id: UUID) -> list[EvalCase]:
        actor.require(Perm.EVALUATION_VIEW)
        async with self._scope(actor.tenant_id) as unit:
            await _assistant(unit, actor, assistant_id)
            return await unit.evals.cases(assistant_id)

    async def replace_cases(self, actor: Principal, assistant_id: UUID, raw: list[EvalCase]) -> list[EvalCase]:
        actor.require(Perm.EVALUATION_MANAGE)
        async with self._scope(actor.tenant_id) as unit:
            await _assistant(unit, actor, assistant_id)
            limits = await unit.limits()
            cases = clean_cases(raw, limits[Limit.EVAL_CASES_PER_ASSISTANT], rules=agent_rules(limits))
            await unit.evals.replace_cases(assistant_id, cases)
            await unit.audit.append("assistant.eval_set_saved", resource=str(assistant_id), actor_type="user",
                                    detail={"by": actor.subject, "cases": len(cases)})
            return await unit.evals.cases(assistant_id)

    async def import_cases(self, actor: Principal, assistant_id: UUID, filename: str, data: bytes) -> list[EvalCase]:
        """Dosyayı okur (biçim ve başlık denetimi), KAYDETMEZ: satırlar düzenleyiciye eklenir; satır kuralları
        düzenleyicide satırın yanında gösterilir, kayıtta burada yeniden denetlenir (replace_cases)."""
        actor.require(Perm.EVALUATION_MANAGE)
        async with self._scope(actor.tenant_id) as unit:
            await _assistant(unit, actor, assistant_id)
        return self._importer.parse(filename, data)

    async def suggest(self, actor: Principal, assistant_id: UUID, existing: list[str]) -> list[EvalCase]:
        """Bağlı koleksiyonlardaki pasajlardan aday sorular (model üretir, KAYDETMEZ). `existing`: düzenleyicide
        henüz kaydedilmemiş sorular da elensin diye. Harcama kiracının portal anahtarına."""
        actor.require(Perm.EVALUATION_MANAGE)
        async with self._scope(actor.tenant_id) as unit:
            assistant = await _assistant(unit, actor, assistant_id)
            saved = [c.question for c in await unit.evals.cases(assistant_id)]
        pool = [Passage(p.document_id, p.filename, p.heading_path, p.content)
                for p in await self._library.sample_passages(actor.tenant_id, assistant.collection_ids,
                                                             SUGGEST_MIN_CHARS, self._suggest_batch * 6)
                ] if assistant.collection_ids else []
        if not pool:                          # hazır dokümanın her zaman parçası vardır: boş havuz = hazır doküman yok
            raise AppError("eval_no_documents", 422, "Asistana bağlı koleksiyonda hazır doküman yok")
        passages = spread([p for p in pool if len(p.content) >= SUGGEST_FLOOR_CHARS], self._suggest_batch)
        if not passages:
            raise AppError("eval_no_text", 422, "Bağlı dokümanlarda soru çıkarmaya yetecek metin yok")
        for _ in range(2):                    # okunamayan cevap bir kez yeniden istenir
            raw = await self._probe.complete(actor, SUGGEST_ROLE, SUGGEST_SYSTEM, suggest_prompt(passages), 0.3)
            suggestions = parse_suggestions(raw, passages, [*saved, *existing])
            if suggestions:
                return suggestions
        raise AppError("eval_suggestion_failed", 502, "Öneri üretilemedi; tekrar dene")

    async def start(self, actor: Principal, assistant_id: UUID,
                    draft: tuple[Definition, list[UUID]] | None = None,
                    target: EvalTarget = EvalTarget.DRAFT,
                    repeats: int = 1) -> EvalRun:
        """Kaydedilmiş asistanı ya da formdaki kaydedilmemiş ayarları (taslak) değerlendirir; `target` test /
        production o ortamın sürümünü (ADR-047)."""
        actor.require(Perm.EVALUATION_MANAGE)
        if target not in TARGETS:
            raise AppError("validation_error", 422, "Hedef: draft, test ya da production")
        async with self._scope(actor.tenant_id) as unit:
            assistant = await _assistant(unit, actor, assistant_id)
            version = None
            if target != EvalTarget.DRAFT:
                draft = None
                version = assistant.test_version if target == EvalTarget.TEST else assistant.published_version
                if version is None:
                    where = "teste yayınla" if target == EvalTarget.TEST else "yayınla"
                    raise AppError("environment_empty", 409, f"Bu ortamda sürüm yok; önce {where}")
            if draft is not None:          # "Koruma kapalı" taslak: asistan izni, gerçek izinlerle ve koşu açılmadan
                require_guard_off_allowed(actor, draft[0])
            cases = await unit.evals.cases(assistant_id)
            if not cases:
                raise AppError("eval_set_empty", 422, "Önce değerlendirme setine soru ekle")
            if await unit.evals.active_run(assistant_id):
                raise AppError("eval_run_active", 409, "Bu asistan için bir değerlendirme zaten sürüyor")
            limits = await unit.limits()
            if await unit.evals.runs_since(24) >= limits[Limit.EVAL_RUNS_PER_DAY]:
                raise AppError("eval_run_limit_reached", 429, "Günlük değerlendirme sınırı doldu")
            if not 1 <= repeats <= min(10, limits[Limit.EVAL_REPEATS_MAX]):
                raise AppError("validation_error", 422,
                               f"Tekrar 1–{min(10, limits[Limit.EVAL_REPEATS_MAX])} arası olmalı")
            snapshot = None if draft is None else {"definition": draft[0].to_dict(),
                                                   "collection_ids": [str(c) for c in draft[1]]}
            run_actor = RunActor(actor.subject, actor.role.value if actor.role else "", actor.groups)
            # Hangi taslakla koştu (yayın kuralları, ADR-043): formdaki taslak ya da kayıtlı taslak
            print_ = fingerprint(draft[0], draft[1]) if draft is not None else assistant.draft_fingerprint
            if version is not None:               # ortam sürümüyle koştu: kurallar o sürümle karşılaştırır
                print_ = await unit.assistants.version_fingerprint(assistant_id, version) or print_
            run_id = await unit.evals.create_run(assistant_id, run_actor, cases, snapshot, print_, target, version,
                                                 repeats)
            await unit.audit.append("assistant.eval_started", resource=str(assistant_id), actor_type="user",
                                    detail={"by": actor.subject, "run_id": str(run_id), "cases": len(cases),
                                            "draft": draft is not None, "target": target, "repeats": repeats})
            await unit.jobs.enqueue(eval_job(self._job_app, actor.tenant_id, run_id))   # aynı transaction (H17)
            run = await unit.evals.run(run_id)
        assert run is not None
        return run

    async def record(self, actor: Principal, assistant_id: UUID, question: str) -> Recording:
        """Kayıt (ADR-047): soru kayıtlı taslakla bir kez çalışır; bağlı sistem okumaları canlı, yazma kuru.
        Okunan yanıtlar senaryo önerisi olur (KAYDEDİLMEZ); araç şemaları değerlendirme için saklanır."""
        actor.require(Perm.EVALUATION_MANAGE)
        question = " ".join(question.split())[:2000]
        if not question:
            raise AppError("validation_error", 422, "Soru boş olamaz")
        async with self._scope(actor.tenant_id) as unit:
            await _assistant(unit, actor, assistant_id)
            limits = await unit.limits()
        reply = await self._probe.ask(actor, assistant_id, question, record=True)
        case, tools, truncated = suggest_record(question, reply.recorded, list(reply.steps), reply.tokens,
                                                agent_rules(limits))
        async with self._scope(actor.tenant_id) as unit:
            await unit.evals.save_mock_tools(assistant_id, tools)
            await unit.audit.append("assistant.eval_recorded", resource=str(assistant_id), actor_type="user",
                                    detail={"by": actor.subject, "calls": len(reply.recorded)})
        return Recording(case, reply.answer, reply.steps, truncated)

    async def mock_tools(self, actor: Principal, assistant_id: UUID) -> list[dict[str, Any]]:
        actor.require(Perm.EVALUATION_VIEW)
        async with self._scope(actor.tenant_id) as unit:
            await _assistant(unit, actor, assistant_id)
            return await unit.evals.mock_tools(assistant_id)

    async def runs(self, actor: Principal, assistant_id: UUID) -> list[EvalRun]:
        actor.require(Perm.EVALUATION_VIEW)
        async with self._scope(actor.tenant_id) as unit:
            await _assistant(unit, actor, assistant_id)
            return await unit.evals.runs(assistant_id, RUN_HISTORY)

    async def detail(self, actor: Principal, assistant_id: UUID, run_id: UUID) -> RunDetail:
        actor.require(Perm.EVALUATION_VIEW)
        async with self._scope(actor.tenant_id) as unit:
            await _assistant(unit, actor, assistant_id)
            run = _own_run(await unit.evals.run(run_id), assistant_id)
            return RunDetail(run, await unit.evals.results(run_id))

    async def compare(self, actor: Principal, assistant_id: UUID, base_run: UUID, other_run: UUID) -> Comparison:
        actor.require(Perm.EVALUATION_VIEW)
        async with self._scope(actor.tenant_id) as unit:
            await _assistant(unit, actor, assistant_id)
            base = _own_run(await unit.evals.run(base_run), assistant_id)
            other = _own_run(await unit.evals.run(other_run), assistant_id)
            if base.id == other.id:
                raise AppError("eval_compare_same_run", 422, "Karşılaştırmak için iki farklı koşu seç")
            if any(r.status is not RunStatus.DONE for r in (base, other)):
                raise AppError("eval_run_not_done", 409, "Yalnızca biten değerlendirmeler karşılaştırılır")
            arms = [Arm(await unit.evals.run_cases(r.id), await unit.evals.results(r.id), r.repeats)
                    for r in (base, other)]
        # Aşama 1: iki koşu hep ayrı zamanda yapılır, süreye karar verilmez
        return compare(*arms, same_settings=base.fingerprint is not None and base.fingerprint == other.fingerprint,
                       side_by_side=False)

    async def cancel(self, actor: Principal, assistant_id: UUID, run_id: UUID) -> EvalRun:
        actor.require(Perm.EVALUATION_MANAGE)
        async with self._scope(actor.tenant_id) as unit:
            await _assistant(unit, actor, assistant_id)
            run = _own_run(await unit.evals.run(run_id, lock=True), assistant_id)
            if run.status in ACTIVE:
                await unit.evals.set_status(run_id, RunStatus.CANCELLED)
            updated = await unit.evals.run(run_id)
        assert updated is not None
        return updated


def _own_run(run: EvalRun | None, assistant_id: UUID) -> EvalRun:
    """Olmayan, başka kurumun ve başka asistanın koşusu aynı 404."""
    if run is None or run.assistant_id != assistant_id:
        raise AppError("not_found", 404, "Değerlendirme bulunamadı")
    return run


async def _assistant(unit: EvalUnit, actor: Principal, assistant_id: UUID) -> EvalAssistant:
    """Değerlendirme uçları modül izninde (YT3 kapsam dışı) ama kullanamadığı asistan kişiye yok (404)."""
    return require_level(actor, await unit.assistants.get(assistant_id), Level.USE)
