"""Asistan bağımlılık uyarıları (ADR-049): asistan başına sorunlar, kurum geneli sayılar, silme öncesi etki."""
from uuid import UUID

from fastapi import APIRouter, Depends

from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.api.studio.schemas import AffectedAssistantOut, AssistantIssuesOut, DependencyIssueOut
from apps.portal_api.wiring.studio import get_dependencies_service
from hisar_core.identity import Principal
from modules.studio.contract import AssistantDependencies, Issue

router = APIRouter()


def _issue(i: Issue) -> DependencyIssueOut:
    return DependencyIssueOut(kind=i.kind, severity=i.severity, target=i.target,  # type: ignore[arg-type]
                              subject=i.subject, message=i.message, version=i.version, case=i.case)


@router.get("/assistants/dependency-issues", response_model=list[AssistantIssuesOut])
async def dependency_issues(principal: Principal = Depends(current_principal),
                            svc: AssistantDependencies = Depends(get_dependencies_service)):
    """Kurum geneli: sorunu olan asistanlar ve sayıları (liste rozeti, genel bakış kartı)."""
    return [AssistantIssuesOut(assistant_id=x.assistant.id, slug=x.assistant.slug, name=x.assistant.name,
                               warnings=x.warnings, infos=len(x.issues) - x.warnings)
            for x in await svc.summary(principal)]


@router.get("/assistants/dependency-impact", response_model=list[AffectedAssistantOut])
async def dependency_impact(connection: str | None = None, skill: str | None = None,
                            principal: Principal = Depends(current_principal),
                            svc: AssistantDependencies = Depends(get_dependencies_service)):
    """Bağlantı silme / araç kapatma / skill geri çekme onayında: etkilenecek asistanlar (silmeden önce)."""
    return [AffectedAssistantOut(id=a.id, slug=a.slug, name=a.name)
            for a in await svc.impact(principal, connection, skill)]


@router.get("/assistants/{assistant_id}/dependencies", response_model=list[DependencyIssueOut])
async def assistant_dependencies(assistant_id: UUID, principal: Principal = Depends(current_principal),
                                 svc: AssistantDependencies = Depends(get_dependencies_service)):
    return [_issue(i) for i in await svc.for_assistant(principal, assistant_id)]
