from fastapi import APIRouter, Depends, Request

from hisar_core.errors import bind_tenant
from modules.knowledge.api.deps import get_search_service, require_service
from modules.knowledge.api.schemas import ChunkOut, SearchIn, SearchOut
from modules.knowledge.domain.search import SearchQuery, clean_query
from modules.knowledge.services.search_service import SearchService

router = APIRouter(dependencies=[Depends(require_service)])


@router.post("/search", response_model=SearchOut)
async def search(body: SearchIn, request: Request, svc: SearchService = Depends(get_search_service)) -> SearchOut:
    bind_tenant(request, body.tenant_id)
    hits = await svc.search(SearchQuery(
        tenant_id=body.tenant_id, collection_ids=tuple(dict.fromkeys(body.collection_ids)),
        text=clean_query(body.query), user_groups=tuple(body.user_groups), top_k=body.top_k,
        lists=tuple(dict.fromkeys(body.lists)),
    ))
    return SearchOut(chunks=[ChunkOut(content=h.content, document_id=h.document_id, filename=h.filename,
                                      heading_path=list(h.heading_path), page_from=h.page_from,
                                      page_to=h.page_to, score=round(h.score, 6)) for h in hits])
