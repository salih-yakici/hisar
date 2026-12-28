"""Asistan değerlendirmesi uçları (ADR-024, docs/03 › Değerlendirme). Hepsi /assistants/{id}/eval altında:
ters vekilde yeni yol açılmaz (/api/assistants/ öneki zaten izinli)."""
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.responses import JSONResponse

from apps.portal_api.api.conversations.chat_io import step_out
from apps.portal_api.api.evaluation.schemas import (
    EvalCandidateOut,
    EvalCaseIO,
    EvalCasesIn,
    EvalComparisonOut,
    EvalEstimateOut,
    EvalMockToolOut,
    EvalRecordIn,
    EvalRecordOut,
    EvalResultOut,
    EvalRunDetailOut,
    EvalRunIn,
    EvalRunOut,
    EvalSuggestIn,
)
from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.api.studio.assistants import definition_in
from apps.portal_api.api.uploads import UPLOAD_BODY, single_file
from apps.portal_api.wiring.conversations import get_feedback_service
from apps.portal_api.wiring.evaluation import get_evaluation_service
from hisar_core.errors import AppError
from hisar_core.identity import Principal
from modules.conversations.contract import ChatStep, FeedbackLoop
from modules.evaluation.contract import CaseResult, EvalCase, EvalRun, Evaluations, MockSpec, ToolExpectation

router = APIRouter(prefix="/assistants/{assistant_id}/eval")
IMPORT_MAX_BYTES = 2 * 1024 * 1024


def case_out(c: EvalCase) -> EvalCaseIO:
    return EvalCaseIO.model_validate(c)


def case_in(c: EvalCaseIO, *, with_id: bool = True) -> EvalCase:
    return EvalCase(c.question, c.expected, tuple(c.must_include), c.source, c.refuse, c.tag,
                    c.id if with_id else None,
                    tuple(ToolExpectation(e.tool, dict(e.args), e.min, e.max) for e in c.expect_tools),
                    tuple(c.forbid_tools), c.behavior, c.max_steps, c.max_tokens,
                    tuple(MockSpec(m.tool, m.response, dict(m.args), m.is_error) for m in c.mocks))


def run_out(r: EvalRun) -> EvalRunOut:
    """Sözleşmenin alanları adlarıyla (S10); `draft` kaydedilmemiş form ayarı (yan yana koşunun
    tabanındaki kopya kayıtlı taslaktır)."""
    return EvalRunOut.of(r, draft=r.draft is not None and r.base_for_run_id is None)


def result_out(r: CaseResult) -> EvalResultOut:
    return EvalResultOut.of(r, verdict=r.verdict.value, steps=[step_out(_step(s)) for s in r.steps])


def _step(d: dict[str, Any]) -> ChatStep:
    return ChatStep(str(d.get("tool", "")), d.get("arguments") or {}, bool(d.get("ok")), d.get("error"),
                    bool(d.get("pending")), d.get("message"), d.get("count"), bool(d.get("empty")),
                    bool(d.get("dry_run")), None, tuple(_step(c) for c in d.get("steps") or ()))


@router.get("/cases", response_model=list[EvalCaseIO])
async def cases(assistant_id: UUID, principal: Principal = Depends(current_principal),
                svc: Evaluations = Depends(get_evaluation_service)):
    return [case_out(c) for c in await svc.cases(principal, assistant_id)]


@router.put("/cases", response_model=list[EvalCaseIO])
async def replace_cases(assistant_id: UUID, body: EvalCasesIn, principal: Principal = Depends(current_principal),
                        svc: Evaluations = Depends(get_evaluation_service)):
    raw = [case_in(c) for c in body.cases]
    return [case_out(c) for c in await svc.replace_cases(principal, assistant_id, raw)]


@router.post(
    "/cases/import",
    response_model=list[EvalCaseIO],
    openapi_extra=UPLOAD_BODY,
)
async def import_cases(assistant_id: UUID, request: Request, principal: Principal = Depends(current_principal),
                       svc: Evaluations = Depends(get_evaluation_service)):
    """Excel/CSV'yi okur ve doğrular; KAYDETMEZ (arayüz tabloya ekler, kullanıcı kaydeder)."""
    too_large = AppError("payload_too_large", 413, f"Dosya en fazla {IMPORT_MAX_BYTES // (1024 * 1024)} MB")
    async with single_file(request, IMPORT_MAX_BYTES, too_large, overhead=0) as file:
        cases = await svc.import_cases(principal, assistant_id, file.filename or "", await file.read())
    return [case_out(c) for c in cases]


@router.post("/suggestions", response_model=list[EvalCaseIO])
async def suggest(assistant_id: UUID, body: EvalSuggestIn, principal: Principal = Depends(current_principal),
                  svc: Evaluations = Depends(get_evaluation_service)):
    """Bağlı dokümanlardan aday sorular; KAYDETMEZ (düzenleyicide seçilip eklenir)."""
    return [case_out(c) for c in await svc.suggest(principal, assistant_id, body.existing)]


@router.get("/runs", response_model=list[EvalRunOut])
async def runs(assistant_id: UUID, principal: Principal = Depends(current_principal),
               svc: Evaluations = Depends(get_evaluation_service)):
    return [run_out(r) for r in await svc.runs(principal, assistant_id)]


@router.post("/runs", response_model=EvalRunOut, status_code=202)
async def start(assistant_id: UUID, body: EvalRunIn, principal: Principal = Depends(current_principal),
                svc: Evaluations = Depends(get_evaluation_service)):
    draft = (definition_in(body.draft.definition), body.draft.collection_ids) if body.draft else None
    run = await svc.start(principal, assistant_id, draft, body.target, body.repeats, body.base)
    return JSONResponse(run_out(run).model_dump(mode="json"), status_code=202)


@router.post("/record", response_model=EvalRecordOut)
async def record(assistant_id: UUID, body: EvalRecordIn, principal: Principal = Depends(current_principal),
                 svc: Evaluations = Depends(get_evaluation_service)):
    """Kayıt (ADR-047): soruyu kayıtlı taslakla bir kez çalıştırır — bağlı sistem OKUMALARI canlı, yazma kuru —
    ve okunan yanıtlarla senaryo önerir. Senaryo KAYDEDİLMEZ (düzenleyiciye eklenir); araç şemaları kaydedilir."""
    r = await svc.record(principal, assistant_id, body.question)
    return EvalRecordOut.of(r, steps=[step_out(_step(s)) for s in r.steps])


@router.get("/mock-tools", response_model=list[EvalMockToolOut])
async def mock_tools(assistant_id: UUID, principal: Principal = Depends(current_principal),
                     svc: Evaluations = Depends(get_evaluation_service)):
    """Değerlendirmede kullanılan kayıtlı araç şemaları (bağlı sisteme gidilmeden araç listesi)."""
    return [EvalMockToolOut(connection=t["connection"], tool=t["tool"], recorded_at=t["recorded_at"])
            for t in await svc.mock_tools(principal, assistant_id)]


@router.get("/compare", response_model=EvalComparisonOut)
async def compare(assistant_id: UUID, base: UUID, other: UUID, principal: Principal = Depends(current_principal),
                  svc: Evaluations = Depends(get_evaluation_service)):
    """Biten iki koşuyu soru başına karşılaştırır (IAK): `base` eski, `other` yeni."""
    return EvalComparisonOut.of(await svc.compare(principal, assistant_id, base, other))


@router.get("/estimate", response_model=EvalEstimateOut)
async def estimate(assistant_id: UUID, repeats: int = Query(1, ge=1, le=10),
                   principal: Principal = Depends(current_principal),
                   svc: Evaluations = Depends(get_evaluation_service)):
    """Yan yana koşunun süre ve token tahmini (iki kol birlikte) ve kalan günlük hak."""
    return EvalEstimateOut.of(await svc.estimate(principal, assistant_id, repeats))


@router.get("/runs/{run_id}", response_model=EvalRunDetailOut)
async def detail(assistant_id: UUID, run_id: UUID, principal: Principal = Depends(current_principal),
                 svc: Evaluations = Depends(get_evaluation_service)):
    d = await svc.detail(principal, assistant_id, run_id)
    return EvalRunDetailOut(run=run_out(d.run), results=[result_out(r) for r in d.results])


@router.post("/runs/{run_id}/cancel", response_model=EvalRunOut)
async def cancel(assistant_id: UUID, run_id: UUID, principal: Principal = Depends(current_principal),
                 svc: Evaluations = Depends(get_evaluation_service)):
    return run_out(await svc.cancel(principal, assistant_id, run_id))


# --- Değerlendirme adayları: kullanıcıların paylaştığı geri bildirim (ADR-036) ---------------------------

@router.get("/candidates", response_model=list[EvalCandidateOut])
async def candidates(assistant_id: UUID, principal: Principal = Depends(current_principal),
                     svc: FeedbackLoop = Depends(get_feedback_service)):
    """Owner/admin: kullanıcıların açıkça paylaştığı, maskeli soru + cevaplar; önce beğenilmeyenler."""
    return [EvalCandidateOut.model_validate(c) for c in await svc.candidates(principal, assistant_id)]


@router.post("/candidates/{candidate_id}/accept", response_model=list[EvalCaseIO])
async def accept_candidate(assistant_id: UUID, candidate_id: UUID, body: EvalCaseIO,
                           principal: Principal = Depends(current_principal),
                           svc: FeedbackLoop = Depends(get_feedback_service)):
    """Adayı yöneticinin düzelttiği soru / beklenen cevapla sete ekler; güncel seti döner."""
    case = case_in(body, with_id=False)
    return [case_out(c) for c in await svc.accept(principal, assistant_id, candidate_id, case)]


@router.post("/candidates/{candidate_id}/dismiss", status_code=204)
async def dismiss_candidate(assistant_id: UUID, candidate_id: UUID, principal: Principal = Depends(current_principal),
                            svc: FeedbackLoop = Depends(get_feedback_service)):
    await svc.dismiss(principal, assistant_id, candidate_id)
    return Response(status_code=204)
