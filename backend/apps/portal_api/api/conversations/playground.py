from fastapi import APIRouter, Depends

from apps.portal_api.api.conversations.schemas import ModelOut
from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.dependencies import get_model_catalog
from hisar_core.identity import Principal
from modules.inference.contract import ModelCatalog

router = APIRouter(prefix="/playground")


CUSTOMER_ROLES = ("strong", "medium", "embedding")


@router.get("/models", response_model=list[ModelOut])
async def models(_: Principal = Depends(current_principal), catalog: ModelCatalog = Depends(get_model_catalog)):
    """Kurumun API'de kullanacağı model adları (rol başına). Ad models.toml'dan; değişince burası da değişir."""
    return [ModelOut(role=r, name=catalog.name(r), kind=catalog.model(r).kind) for r in CUSTOMER_ROLES]
