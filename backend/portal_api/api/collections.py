from uuid import UUID

from fastapi import APIRouter, Depends, Response

from hisar_core.identity import Principal
from portal_api.api.schemas import CollectionCreateIn, CollectionOut, CollectionUpdateIn
from portal_api.api.security import current_principal
from portal_api.dependencies import get_collections_service
from portal_api.domain.collection import Collection
from portal_api.services.collections_service import CollectionsService

router = APIRouter(prefix="/collections")


def collection_out(c: Collection) -> CollectionOut:
    return CollectionOut(id=c.id, name=c.name, description=c.description, allowed_groups=list(c.allowed_groups),
                         document_count=c.document_count, ready_count=c.ready_count, total_bytes=c.total_bytes,
                         created_at=c.created_at, updated_at=c.updated_at)


@router.get("", response_model=list[CollectionOut])
async def list_collections(principal: Principal = Depends(current_principal),
                           svc: CollectionsService = Depends(get_collections_service)):
    return [collection_out(c) for c in await svc.list(principal)]


@router.post("", response_model=CollectionOut, status_code=201)
async def create(body: CollectionCreateIn, principal: Principal = Depends(current_principal),
                 svc: CollectionsService = Depends(get_collections_service)):
    return collection_out(await svc.create(principal, body.name, body.description, body.allowed_groups))


@router.patch("/{collection_id}", response_model=CollectionOut)
async def update(collection_id: UUID, body: CollectionUpdateIn, principal: Principal = Depends(current_principal),
                 svc: CollectionsService = Depends(get_collections_service)):
    return collection_out(await svc.update(
        principal, collection_id, body.name, body.description, body.allowed_groups,
        description_set="description" in body.model_fields_set,
    ))


@router.delete("/{collection_id}", status_code=204)
async def delete(collection_id: UUID, principal: Principal = Depends(current_principal),
                 svc: CollectionsService = Depends(get_collections_service)):
    await svc.delete(principal, collection_id)
    return Response(status_code=204)
