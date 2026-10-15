"""Kurumun seçebileceği modeller (H18): asistan sihirbazı ve playground listesi. Rol saklanır, ekranda modelin
gerçek adı görünür (`hisar-…`); liste inference kataloğundan (`available_models`)."""
from fastapi import APIRouter, Depends

from apps.portal_api.api.inference.schemas import AvailableModelOut
from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.dependencies import get_model_catalog
from hisar_core.identity import Principal
from modules.inference.contract import ModelCatalog

router = APIRouter(prefix="/models")


@router.get("", response_model=list[AvailableModelOut])
async def available(principal: Principal = Depends(current_principal),
                    catalog: ModelCatalog = Depends(get_model_catalog)):
    return [AvailableModelOut(role=m.role, name=m.name, context=m.context)
            for m in catalog.available_models(principal.tenant_id)]
