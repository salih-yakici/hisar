from fastapi import APIRouter, Depends

from apps.portal_api.api.conversations.schemas import ModelOut
from apps.portal_api.api.platform.security import current_principal
from apps.shared.wiring.catalog import get_model_catalog
from hisar_core.identity import Principal
from modules.inference.contract import ModelCatalog

router = APIRouter(prefix="/playground")


@router.get("/models", response_model=list[ModelOut])
async def models(principal: Principal = Depends(current_principal),
                 catalog: ModelCatalog = Depends(get_model_catalog)):
    """Kurumun API'de kullanacağı modeller (rol başına; kural inference `api_models`). Ad models.toml'dan."""
    return [ModelOut.of(m) for m in catalog.api_models(principal.tenant_id)]
