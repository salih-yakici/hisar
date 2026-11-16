from fastapi import APIRouter, Depends, Request

from hisar_core.errors import AppError, bind_tenant
from modules.knowledge.api.deps import get_caller, get_search_service, require_service
from modules.knowledge.api.schemas import ChunkOut, SearchIn, SearchOut
from modules.knowledge.domain.search import SearchQuery, clean_query
from modules.knowledge.services.search_service import SearchService
from modules.platform.contract import ApiKeyIdentity

router = APIRouter(dependencies=[Depends(require_service)])


@router.post("/search", response_model=SearchOut)
async def search(body: SearchIn, request: Request, svc: SearchService = Depends(get_search_service),
                 caller: ApiKeyIdentity = Depends(get_caller)) -> SearchOut:
    # Kurum ve gruplar çağıranın anahtarından (SG F0); eski istemcinin gönderdiği kurum uyuşmazsa varlık sızdırmadan 404
    if body.tenant_id is not None and body.tenant_id != caller.tenant_id:
        raise AppError("not_found", 404, "Bulunamadı")
    bind_tenant(request, caller.tenant_id)
    hits = await svc.search(SearchQuery(
        tenant_id=caller.tenant_id, collection_ids=tuple(dict.fromkeys(body.collection_ids)),
        text=clean_query(body.query), user_groups=caller.user_groups, top_k=body.top_k,
        lists=tuple(dict.fromkeys(body.lists)),
    ))
    return SearchOut(chunks=[ChunkOut(content=h.content, document_id=h.document_id, filename=h.filename,
                                      heading_path=list(h.heading_path), page_from=h.page_from,
                                      page_to=h.page_to, score=round(h.score, 6)) for h in hits])
