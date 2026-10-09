from uuid import UUID

from fastapi import APIRouter, Depends, Response
from fastapi.responses import StreamingResponse

from hisar_core.identity import Principal
from portal_api.api.chat_io import chat_out, sse_response
from portal_api.api.schemas import (
    ChatOut,
    CollectionCreateIn,
    CollectionOut,
    CollectionUpdateIn,
    PortalChatIn,
    SearchChunkOut,
    SearchIn,
    SearchOut,
)
from portal_api.api.security import current_principal
from portal_api.dependencies import (
    get_chat_service,
    get_collections_service,
    get_conversation_service,
    get_search_service,
)
from portal_api.domain.chat import ChatMessage
from portal_api.domain.collection import Collection
from portal_api.domain.conversation import Target
from portal_api.services.chat_service import ChatService
from portal_api.services.collections_service import CollectionsService
from portal_api.services.conversation_service import ConversationService
from portal_api.services.search_service import SearchService

router = APIRouter(prefix="/collections")


def collection_out(c: Collection) -> CollectionOut:
    return CollectionOut(id=c.id, name=c.name, description=c.description, allowed_groups=list(c.allowed_groups),
                         document_count=c.document_count, ready_count=c.ready_count, failed_count=c.failed_count,
                         total_bytes=c.total_bytes,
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


@router.post("/{collection_id}/search", response_model=SearchOut)
async def search(collection_id: UUID, body: SearchIn, principal: Principal = Depends(current_principal),
                 svc: SearchService = Depends(get_search_service)):
    hits = await svc.search(principal, collection_id, body.query, body.top_k)
    return SearchOut(chunks=[SearchChunkOut(content=h.content, document_id=h.document_id, filename=h.filename,
                                            heading_path=list(h.heading_path), page_from=h.page_from,
                                            page_to=h.page_to, score=h.score) for h in hits])


@router.post("/{collection_id}/chat", response_model=ChatOut)
async def chat(collection_id: UUID, body: PortalChatIn, principal: Principal = Depends(current_principal),
               svc: ChatService = Depends(get_chat_service),
               conversations: ConversationService = Depends(get_conversation_service)):
    """`message` (+ `conversation_id`): konuşma geçmişiyle, sunucuda saklanır (ADR-032); `messages`: durumsuz."""
    if body.message is not None:
        return chat_out(await conversations.ask(principal, Target("collection", collection_id), body.conversation_id,
                                                body.message, body.attachment_ids))
    return chat_out(await svc.ask(principal, collection_id, [ChatMessage(m.role, m.content) for m in body.messages]))


@router.post("/{collection_id}/chat/stream", response_class=StreamingResponse,
             responses={200: {"content": {"text/event-stream": {}}}})
async def chat_stream(collection_id: UUID, body: PortalChatIn, principal: Principal = Depends(current_principal),
                      svc: ChatService = Depends(get_chat_service),
                      conversations: ConversationService = Depends(get_conversation_service)):
    """Akışlı "Asistana sor" (SSE)."""
    if body.message is not None:
        return await sse_response(await conversations.stream(
            principal, Target("collection", collection_id), body.conversation_id, body.message, body.attachment_ids))
    return await sse_response(await svc.stream(principal, collection_id,
                                               [ChatMessage(m.role, m.content) for m in body.messages]))
