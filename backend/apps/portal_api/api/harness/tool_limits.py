"""Kurumun araç sınırları (DYS, ADR-076 eki): /tenants/me/tool-limits. Okuma asistan düzenleyenin, değiştirme
`harness.tasks.limits` izninin; değişiklik `audit_log`'da (`limit.changed`, "kurum:" izi)."""
from fastapi import APIRouter, Depends, Response

from apps.portal_api.api.harness.schemas import TaskLimitIn, TaskLimitResetIn, ToolLimitOut
from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.wiring.tasks import get_tool_limits
from hisar_core.identity import Principal
from hisar_core.permissions import Perm
from modules.harness.services.task_limits import TaskLimitsService

router = APIRouter(prefix="/tenants/me/tool-limits")


@router.get("", response_model=list[ToolLimitOut])
async def tool_limits(principal: Principal = Depends(current_principal),
                      svc: TaskLimitsService = Depends(get_tool_limits)):
    """Bir cevaptaki araç çağrısı sınırları: toplam ve aynı araç."""
    principal.require(Perm.ASSISTANTS_MANAGE)
    rows, _ = await svc.view(principal)
    return [ToolLimitOut.model_validate(r) for r in rows]


@router.put("/{key}", status_code=204)
async def set_tool_limit(key: str, body: TaskLimitIn, principal: Principal = Depends(current_principal),
                         svc: TaskLimitsService = Depends(get_tool_limits)):
    """Kurumun aralığında; aynı aracın sınırı toplamı geçemez. Sonraki mesajda geçerli."""
    await svc.change(principal, key, body.value, body.reason)
    return Response(status_code=204)


@router.post("/{key}/reset", status_code=204)
async def reset_tool_limit(key: str, body: TaskLimitResetIn, principal: Principal = Depends(current_principal),
                           svc: TaskLimitsService = Depends(get_tool_limits)):
    await svc.reset(principal, key, body.reason)
    return Response(status_code=204)
