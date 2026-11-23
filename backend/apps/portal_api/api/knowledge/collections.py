from uuid import UUID

from fastapi import APIRouter, Depends, Response
from fastapi.responses import StreamingResponse

from apps.portal_api.api.conversations.chat_io import chat_out, sse_response
from apps.portal_api.api.conversations.schemas import ChatOut, PortalChatIn
from apps.portal_api.api.knowledge.schemas import (
    CollectionCreateIn,
    CollectionImpactOut,
    CollectionOut,
    CollectionUpdateIn,
    SearchChunkOut,
    SearchIn,
    SearchOut,
)
from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.wiring.conversations import get_chat_service, get_conversation_service
from apps.portal_api.wiring.knowledge import get_collection_archive, get_collections_service, get_search_service
from hisar_core.identity import Principal
from modules.conversations.contract import Chat, ChatMessage, Conversations, Target, TargetKind
from modules.knowledge.contract import (
    Collection,
    CollectionArchiving,
    Collections,
    CollectionSearch,
    LevelGroups,
    access_level,
    can_change_access,
)

router = APIRouter(prefix="/collections")


def collection_out(c: Collection, principal: Principal) -> CollectionOut:
    level = access_level(principal, c)
    assert level is not None                     # servis yalnızca kullanabildiğini döner
    groups = can_change_access(principal)        # kademe grupları yalnızca erişimi değiştirebilene
    hidden = {} if groups else {"view_groups": None, "edit_groups": None, "delete_groups": None}
    return CollectionOut.of(c, access=level.name.lower(), **hidden)


def _levels(body: CollectionCreateIn | CollectionUpdateIn) -> LevelGroups:
    return LevelGroups(body.view_groups, body.edit_groups, body.delete_groups)


@router.get("", response_model=list[CollectionOut])
async def list_collections(principal: Principal = Depends(current_principal),
                           svc: Collections = Depends(get_collections_service)):
    return [collection_out(c, principal) for c in await svc.list(principal)]


@router.post("", response_model=CollectionOut, status_code=201)
async def create(body: CollectionCreateIn, principal: Principal = Depends(current_principal),
                 svc: Collections = Depends(get_collections_service)):
    return collection_out(await svc.create(principal, body.name, body.description, body.allowed_groups,
                                           levels=_levels(body), **body.model_dump(include={"api_access"})), principal)


@router.patch("/{collection_id}", response_model=CollectionOut)
async def update(collection_id: UUID, body: CollectionUpdateIn, principal: Principal = Depends(current_principal),
                 svc: Collections = Depends(get_collections_service)):
    """Ad / açıklama `düzenler` kademesiyle; kademe grupları ve genel API yalnızca modül izniyle (YT3)."""
    return collection_out(await svc.update(
        principal, collection_id, body.name, body.description, body.allowed_groups,
        description_set="description" in body.model_fields_set, levels=_levels(body),
        **body.model_dump(include={"api_access"}),
    ), principal)


# --- arşiv ve kalıcı silme (YT3 K12 b, K13; asistan arşivinin eşi) -------------------------------------------
@router.get("/{collection_id}/archive-impact", response_model=CollectionImpactOut)
async def archive_impact(collection_id: UUID, principal: Principal = Depends(current_principal),
                         svc: CollectionArchiving = Depends(get_collection_archive)):
    i = await svc.impact(principal, collection_id)
    return CollectionImpactOut.model_validate(i)


@router.post("/{collection_id}/archive", status_code=204)
async def archive(collection_id: UUID, principal: Principal = Depends(current_principal),
                  svc: CollectionArchiving = Depends(get_collection_archive)):
    """Arşivle (düzenler): aramada, asistanlarda ve sohbette kullanılmaz; alım süren doküman varsa 409."""
    await svc.archive(principal, collection_id)
    return Response(status_code=204)


@router.post("/{collection_id}/unarchive", status_code=204)
async def unarchive(collection_id: UUID, principal: Principal = Depends(current_principal),
                    svc: CollectionArchiving = Depends(get_collection_archive)):
    await svc.unarchive(principal, collection_id)
    return Response(status_code=204)


@router.delete("/{collection_id}", status_code=204)
async def delete(collection_id: UUID, principal: Principal = Depends(current_principal),
                 svc: CollectionArchiving = Depends(get_collection_archive)):
    """Kalıcı silme: yalnızca arşivden; knowledge.collections.delete ya da siler kademesi. Kademeyle ve kurumda dört
    göz açıksa 202 + istek (`resource_delete`)."""
    await svc.delete(principal, collection_id)
    return Response(status_code=204)


@router.post("/{collection_id}/search", response_model=SearchOut)
async def search(collection_id: UUID, body: SearchIn, principal: Principal = Depends(current_principal),
                 svc: CollectionSearch = Depends(get_search_service)):
    hits = await svc.search(principal, collection_id, body.query, body.top_k)
    return SearchOut(chunks=[SearchChunkOut.model_validate(h) for h in hits])


@router.post("/{collection_id}/chat", response_model=ChatOut)
async def chat(collection_id: UUID, body: PortalChatIn, principal: Principal = Depends(current_principal),
               svc: Chat = Depends(get_chat_service),
               conversations: Conversations = Depends(get_conversation_service)):
    """`message` (+ `conversation_id`): konuşma geçmişiyle, sunucuda saklanır (ADR-032); `messages`: durumsuz."""
    if body.message is not None:
        return chat_out(await conversations.ask(principal, Target(TargetKind.COLLECTION, collection_id),
                                                body.conversation_id, body.message, body.attachment_ids))
    return chat_out(await svc.ask(principal, collection_id, [ChatMessage(m.role, m.content) for m in body.stateless()]))


@router.post("/{collection_id}/chat/stream", response_class=StreamingResponse,
             responses={200: {"content": {"text/event-stream": {}}}})
async def chat_stream(collection_id: UUID, body: PortalChatIn, principal: Principal = Depends(current_principal),
                      svc: Chat = Depends(get_chat_service),
                      conversations: Conversations = Depends(get_conversation_service)):
    """Akışlı "Asistana sor" (SSE)."""
    if body.message is not None:
        return await sse_response(await conversations.stream(
            principal, Target(TargetKind.COLLECTION, collection_id), body.conversation_id, body.message,
            body.attachment_ids))
    return await sse_response(await svc.stream(principal, collection_id,
                                               [ChatMessage(m.role, m.content) for m in body.stateless()]))
