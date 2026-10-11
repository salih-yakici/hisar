"""Asistan değerlendirmesi uçları (ADR-024, docs/03 › Değerlendirme). Hepsi /assistants/{id}/eval altında:
ters vekilde yeni yol açılmaz (/api/assistants/ öneki zaten izinli)."""
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import JSONResponse
from starlette.datastructures import UploadFile

from hisar_core.errors import AppError
from hisar_core.identity import Principal
from portal_api.api.assistants import _definition_in
from portal_api.api.chat_io import step_out
from portal_api.api.schemas import (
    ChatSourceOut,
    EvalCandidateOut,
    EvalCaseIO,
    EvalCasesIn,
    EvalMockIO,
    EvalMockToolOut,
    EvalRecordIn,
    EvalRecordOut,
    EvalResultOut,
    EvalRunDetailOut,
    EvalRunIn,
    EvalRunOut,
    EvalSourceOut,
    EvalSuggestIn,
    EvalToolIO,
)
from portal_api.api.security import current_principal
from portal_api.dependencies import get_evaluation_service, get_feedback_service
from portal_api.domain.chat import ChatStep
from portal_api.domain.evaluation import CaseResult, EvalCase, EvalRun, MockSpec, ToolExpectation
from portal_api.services.evaluation_service import EvaluationService
from portal_api.services.feedback_service import FeedbackService

router = APIRouter(prefix="/assistants/{assistant_id}/eval")
IMPORT_MAX_BYTES = 2 * 1024 * 1024


def case_out(c: EvalCase) -> EvalCaseIO:
    return EvalCaseIO(id=c.id, question=c.question, expected=c.expected, must_include=list(c.must_include),
                      source=c.source, refuse=c.refuse, tag=c.tag,
                      expect_tools=[EvalToolIO(tool=e.tool, args=e.args, min=e.min, max=e.max) for e in c.expect_tools],
                      forbid_tools=list(c.forbid_tools), behavior=c.behavior,  # type: ignore[arg-type]
                      max_steps=c.max_steps, max_tokens=c.max_tokens,
                      mocks=[EvalMockIO(tool=m.tool, args=m.args, response=m.response, is_error=m.is_error)
                             for m in c.mocks])


def case_in(c: EvalCaseIO, with_id: bool = True) -> EvalCase:
    return EvalCase(c.question, c.expected, tuple(c.must_include), c.source, c.refuse, c.tag,
                    c.id if with_id else None,
                    tuple(ToolExpectation(e.tool, dict(e.args), e.min, e.max) for e in c.expect_tools),
                    tuple(c.forbid_tools), c.behavior, c.max_steps, c.max_tokens,
                    tuple(MockSpec(m.tool, m.response, dict(m.args), m.is_error) for m in c.mocks))


def run_out(r: EvalRun) -> EvalRunOut:
    return EvalRunOut(id=r.id, status=r.status.value, draft=r.draft is not None, target=r.target, version=r.version,
                      total=r.total, done=r.done,
                      passed=r.passed, partial=r.partial, failed=r.failed, error=r.error, created_at=r.created_at,
                      started_at=r.started_at, finished_at=r.finished_at)


def result_out(r: CaseResult) -> EvalResultOut:
    return EvalResultOut(position=r.position, case_id=r.case_id, question=r.question, expected=r.expected,
                         refuse=r.refuse, answer=r.answer, verdict=r.verdict.value, reason=r.reason,
                         must_include_ok=r.must_include_ok, source_ok=r.source_ok, refuse_ok=r.refuse_ok,
                         passed=r.passed, sources=[EvalSourceOut(**s) for s in r.sources], duration_ms=r.duration_ms,
                         tokens=r.tokens, steps=[step_out(_step(s)) for s in r.steps], tools_ok=r.tools_ok,
                         behavior_ok=r.behavior_ok, budget_ok=r.budget_ok, step_count=r.step_count,
                         notes=list(r.notes))


def _step(d: dict) -> ChatStep:
    return ChatStep(str(d.get("tool", "")), d.get("arguments") or {}, bool(d.get("ok")), d.get("error"),
                    bool(d.get("pending")), d.get("message"), d.get("count"), bool(d.get("empty")),
                    bool(d.get("dry_run")), None, tuple(_step(c) for c in d.get("steps") or ()))


@router.get("/cases", response_model=list[EvalCaseIO])
async def cases(assistant_id: UUID, principal: Principal = Depends(current_principal),
                svc: EvaluationService = Depends(get_evaluation_service)):
    return [case_out(c) for c in await svc.cases(principal, assistant_id)]


@router.put("/cases", response_model=list[EvalCaseIO])
async def replace_cases(assistant_id: UUID, body: EvalCasesIn, principal: Principal = Depends(current_principal),
                        svc: EvaluationService = Depends(get_evaluation_service)):
    raw = [case_in(c) for c in body.cases]
    return [case_out(c) for c in await svc.replace_cases(principal, assistant_id, raw)]


@router.post(
    "/cases/import",
    response_model=list[EvalCaseIO],
    openapi_extra={"requestBody": {"required": True, "content": {"multipart/form-data": {"schema": {
        "type": "object", "required": ["file"], "properties": {"file": {"type": "string", "format": "binary"}},
    }}}}},
)
async def import_cases(assistant_id: UUID, request: Request, principal: Principal = Depends(current_principal),
                       svc: EvaluationService = Depends(get_evaluation_service)):
    """Excel/CSV'yi okur ve doğrular; KAYDETMEZ (arayüz tabloya ekler, kullanıcı kaydeder)."""
    length = request.headers.get("content-length")
    if length is None or not length.isdigit():
        raise AppError("validation_error", 422, "Content-Length gerekli")
    if int(length) > IMPORT_MAX_BYTES:
        raise AppError("payload_too_large", 413, f"Dosya en fazla {IMPORT_MAX_BYTES // (1024 * 1024)} MB")
    form = await request.form(max_files=1, max_fields=1)
    try:
        file = form.get("file")
        if not isinstance(file, UploadFile):
            raise AppError("validation_error", 422, "Çok parçalı gövdede 'file' alanı gerekli")
        data = await file.read()
        cases = await svc.import_cases(principal, assistant_id, file.filename or "", data)
    finally:
        await form.close()
    return [case_out(c) for c in cases]


@router.post("/suggestions", response_model=list[EvalCaseIO])
async def suggest(assistant_id: UUID, body: EvalSuggestIn, principal: Principal = Depends(current_principal),
                  svc: EvaluationService = Depends(get_evaluation_service)):
    """Bağlı dokümanlardan aday sorular; KAYDETMEZ (düzenleyicide seçilip eklenir)."""
    return [case_out(c) for c in await svc.suggest(principal, assistant_id, body.existing)]


@router.get("/runs", response_model=list[EvalRunOut])
async def runs(assistant_id: UUID, principal: Principal = Depends(current_principal),
               svc: EvaluationService = Depends(get_evaluation_service)):
    return [run_out(r) for r in await svc.runs(principal, assistant_id)]


@router.post("/runs", response_model=EvalRunOut, status_code=202)
async def start(assistant_id: UUID, body: EvalRunIn, principal: Principal = Depends(current_principal),
                svc: EvaluationService = Depends(get_evaluation_service)):
    draft = (_definition_in(body.draft.definition), body.draft.collection_ids) if body.draft else None
    run = await svc.start(principal, assistant_id, draft, body.target)
    return JSONResponse(run_out(run).model_dump(mode="json"), status_code=202)


@router.post("/record", response_model=EvalRecordOut)
async def record(assistant_id: UUID, body: EvalRecordIn, principal: Principal = Depends(current_principal),
                 svc: EvaluationService = Depends(get_evaluation_service)):
    """Kayıt (ADR-047): soruyu kayıtlı taslakla bir kez çalıştırır — bağlı sistem OKUMALARI canlı, yazma kuru —
    ve okunan yanıtlarla senaryo önerir. Senaryo KAYDEDİLMEZ (düzenleyiciye eklenir); araç şemaları kaydedilir."""
    r = await svc.record(principal, assistant_id, body.question)
    return EvalRecordOut(case=case_out(r.case), answer=r.answer, steps=[step_out(s) for s in r.steps],
                         truncated=r.truncated)


@router.get("/mock-tools", response_model=list[EvalMockToolOut])
async def mock_tools(assistant_id: UUID, principal: Principal = Depends(current_principal),
                     svc: EvaluationService = Depends(get_evaluation_service)):
    """Değerlendirmede kullanılan kayıtlı araç şemaları (bağlı sisteme gidilmeden araç listesi)."""
    return [EvalMockToolOut(connection=t["connection"], tool=t["tool"], recorded_at=t["recorded_at"])
            for t in await svc.mock_tools(principal, assistant_id)]


@router.get("/runs/{run_id}", response_model=EvalRunDetailOut)
async def detail(assistant_id: UUID, run_id: UUID, principal: Principal = Depends(current_principal),
                 svc: EvaluationService = Depends(get_evaluation_service)):
    d = await svc.detail(principal, assistant_id, run_id)
    return EvalRunDetailOut(run=run_out(d.run), results=[result_out(r) for r in d.results])


@router.post("/runs/{run_id}/cancel", response_model=EvalRunOut)
async def cancel(assistant_id: UUID, run_id: UUID, principal: Principal = Depends(current_principal),
                 svc: EvaluationService = Depends(get_evaluation_service)):
    return run_out(await svc.cancel(principal, assistant_id, run_id))


# --- Değerlendirme adayları: kullanıcıların paylaştığı geri bildirim (ADR-036) ---------------------------

@router.get("/candidates", response_model=list[EvalCandidateOut])
async def candidates(assistant_id: UUID, principal: Principal = Depends(current_principal),
                     svc: FeedbackService = Depends(get_feedback_service)):
    """Owner/admin: kullanıcıların açıkça paylaştığı, maskeli soru + cevaplar; önce beğenilmeyenler."""
    return [EvalCandidateOut(id=c.id, rating=c.rating, reason=c.reason, note=c.note, question=c.question,
                             answer=c.answer, sources=[ChatSourceOut(**s) for s in c.sources], created_at=c.created_at)
            for c in await svc.candidates(principal, assistant_id)]


@router.post("/candidates/{candidate_id}/accept", response_model=list[EvalCaseIO])
async def accept_candidate(assistant_id: UUID, candidate_id: UUID, body: EvalCaseIO,
                           principal: Principal = Depends(current_principal),
                           svc: FeedbackService = Depends(get_feedback_service)):
    """Adayı yöneticinin düzelttiği soru / beklenen cevapla sete ekler; güncel seti döner."""
    case = case_in(body, with_id=False)
    return [case_out(c) for c in await svc.accept(principal, assistant_id, candidate_id, case)]


@router.post("/candidates/{candidate_id}/dismiss", status_code=204)
async def dismiss_candidate(assistant_id: UUID, candidate_id: UUID, principal: Principal = Depends(current_principal),
                            svc: FeedbackService = Depends(get_feedback_service)):
    await svc.dismiss(principal, assistant_id, candidate_id)
    return Response(status_code=204)
