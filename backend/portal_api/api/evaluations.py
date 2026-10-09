"""Asistan değerlendirmesi uçları (ADR-024, docs/03 › Değerlendirme). Hepsi /assistants/{id}/eval altında:
ters vekilde yeni yol açılmaz (/api/assistants/ öneki zaten izinli)."""
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import JSONResponse
from starlette.datastructures import UploadFile

from hisar_core.errors import AppError
from hisar_core.identity import Principal
from portal_api.api.assistants import _definition_in
from portal_api.api.schemas import (
    ChatSourceOut,
    EvalCandidateOut,
    EvalCaseIO,
    EvalCasesIn,
    EvalResultOut,
    EvalRunDetailOut,
    EvalRunIn,
    EvalRunOut,
    EvalSourceOut,
    EvalSuggestIn,
)
from portal_api.api.security import current_principal
from portal_api.dependencies import get_evaluation_service, get_feedback_service
from portal_api.domain.evaluation import CaseResult, EvalCase, EvalRun
from portal_api.services.evaluation_service import EvaluationService
from portal_api.services.feedback_service import FeedbackService

router = APIRouter(prefix="/assistants/{assistant_id}/eval")
IMPORT_MAX_BYTES = 2 * 1024 * 1024


def case_out(c: EvalCase) -> EvalCaseIO:
    return EvalCaseIO(id=c.id, question=c.question, expected=c.expected, must_include=list(c.must_include),
                      source=c.source, refuse=c.refuse, tag=c.tag)


def run_out(r: EvalRun) -> EvalRunOut:
    return EvalRunOut(id=r.id, status=r.status.value, draft=r.draft is not None, total=r.total, done=r.done,
                      passed=r.passed, partial=r.partial, failed=r.failed, error=r.error, created_at=r.created_at,
                      started_at=r.started_at, finished_at=r.finished_at)


def result_out(r: CaseResult) -> EvalResultOut:
    return EvalResultOut(position=r.position, case_id=r.case_id, question=r.question, expected=r.expected,
                         refuse=r.refuse, answer=r.answer, verdict=r.verdict.value, reason=r.reason,
                         must_include_ok=r.must_include_ok, source_ok=r.source_ok, refuse_ok=r.refuse_ok,
                         passed=r.passed, sources=[EvalSourceOut(**s) for s in r.sources], duration_ms=r.duration_ms)


@router.get("/cases", response_model=list[EvalCaseIO])
async def cases(assistant_id: UUID, principal: Principal = Depends(current_principal),
                svc: EvaluationService = Depends(get_evaluation_service)):
    return [case_out(c) for c in await svc.cases(principal, assistant_id)]


@router.put("/cases", response_model=list[EvalCaseIO])
async def replace_cases(assistant_id: UUID, body: EvalCasesIn, principal: Principal = Depends(current_principal),
                        svc: EvaluationService = Depends(get_evaluation_service)):
    raw = [EvalCase(c.question, c.expected, tuple(c.must_include), c.source, c.refuse, c.tag, c.id) for c in body.cases]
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
    run = await svc.start(principal, assistant_id, draft)
    return JSONResponse(run_out(run).model_dump(mode="json"), status_code=202)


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
    case = EvalCase(body.question, body.expected, tuple(body.must_include), body.source, body.refuse, body.tag)
    return [case_out(c) for c in await svc.accept(principal, assistant_id, candidate_id, case)]


@router.post("/candidates/{candidate_id}/dismiss", status_code=204)
async def dismiss_candidate(assistant_id: UUID, candidate_id: UUID, principal: Principal = Depends(current_principal),
                            svc: FeedbackService = Depends(get_feedback_service)):
    await svc.dismiss(principal, assistant_id, candidate_id)
    return Response(status_code=204)
