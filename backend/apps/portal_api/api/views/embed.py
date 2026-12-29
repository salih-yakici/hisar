"""Gömme (docs/03 › Gömme, ADR-020). İki yüz:
- portal (oturum çerezi): asistanın gömme ayarı — GET/PUT /assistants/{id}/embed
- api.* (çerezsiz): müşteri arka ucu oturum açar (API anahtarı), iframe sayfası ve sohbeti (opak belirteç)
"""
import json
from collections.abc import AsyncIterator
from html import escape
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlsplit
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Response
from fastapi.responses import HTMLResponse, StreamingResponse

from apps.portal_api.api.conversations.chat_io import SILENCE, paced, pending_out
from apps.portal_api.api.conversations.schemas import ChatIn
from apps.portal_api.api.platform.security import current_principal
from apps.portal_api.api.studio.schemas import EmbedSettingsIn, EmbedSettingsOut
from apps.portal_api.api.views.schemas import (
    EmbedChatOut,
    EmbedPreviewOut,
    EmbedSessionIn,
    EmbedSessionInfoOut,
    EmbedSessionOut,
)
from apps.portal_api.config import get_portal_settings
from apps.portal_api.views.embed import frame_ancestors
from apps.portal_api.views.embed_service import EmbedService
from apps.portal_api.wiring.studio import get_appearance_service
from apps.portal_api.wiring.views import get_embed_service
from hisar_core.errors import AppError, Shared
from hisar_core.identity import Principal
from modules.conversations.contract import (
    ChatAnswer,
    ChatDelta,
    ChatEvent,
    ChatMessage,
    ChatProgress,
    ChatQueued,
    ChatStatus,
)
from modules.studio.contract import AssistantAppearance, EmbedSettings

router = APIRouter()
STATIC = Path(__file__).resolve().parents[2] / "embed_static"
_ASSETS = {"frame.js": "text/javascript", "frame.css": "text/css", "widget.js": "text/javascript"}
_BASE_HEADERS = {"X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer"}

# Pencere metinleri (ADR-023): sunucu çizdiği kısım; frame.js kendi iletilerini <html lang>'a göre seçer
FRAME_TEXT = {
    "tr": {"assistant": "Asistan", "sub": "Kurumunun dokümanlarıyla cevap verir · Hisar", "chat": "Sohbet",
           "intro": "Bir soru sor; cevaplar kaynak numaralarıyla gelir.", "label": "Sorunu yaz",
           "placeholder": "Sorunu yaz… (Enter gönderir)", "send": "Gönder"},
    "en": {"assistant": "Assistant", "sub": "Answers from your organization's documents · Hisar", "chat": "Chat",
           "intro": "Ask a question; answers come with source numbers.", "label": "Type your question",
           "placeholder": "Type your question… (Enter sends)", "send": "Send"},
}


def _settings_out(s: EmbedSettings, svc: EmbedService) -> EmbedSettingsOut:
    base, ttl = svc.public_url, svc.max_ttl_s
    return EmbedSettingsOut.of(s, allowed_origins=s.origins, widget_url=f"{base}/embed/v1/widget.js",
                               sessions_url=f"{base}/v1/embed/sessions", max_ttl_s=ttl)


def _bearer(authorization: str | None) -> str:
    scheme, _, value = (authorization or "").partition(" ")
    return value.strip() if scheme.lower() == "bearer" else ""


@router.get("/assistants/{assistant_id}/embed", response_model=EmbedSettingsOut)
async def get_settings(assistant_id: UUID, principal: Principal = Depends(current_principal),
                       svc: EmbedService = Depends(get_embed_service),
                       appearance: AssistantAppearance = Depends(get_appearance_service)):
    return _settings_out(await appearance.embed_settings(principal, assistant_id), svc)


@router.put("/assistants/{assistant_id}/embed", response_model=EmbedSettingsOut)
async def save_settings(assistant_id: UUID, body: EmbedSettingsIn, principal: Principal = Depends(current_principal),
                        svc: EmbedService = Depends(get_embed_service),
                        appearance: AssistantAppearance = Depends(get_appearance_service)):
    return _settings_out(await appearance.save_embed_settings(
        principal, assistant_id, origins=body.allowed_origins,
        **body.model_dump(include={"enabled", "write_enabled", "environment"})), svc)


@router.post("/assistants/{assistant_id}/embed/preview", response_model=EmbedPreviewOut, status_code=201)
async def preview(assistant_id: UUID, principal: Principal = Depends(current_principal),
                  svc: EmbedService = Depends(get_embed_service)):
    """Portalda pencere önizlemesi (owner/admin): müşterinin göreceği pencerenin aynısı, 10 dakikalık oturumla;
    yalnızca portalın adresinde çerçevelenir. Gömme kapalıyken de açılır."""
    origin = urlsplit(get_portal_settings().portal_url)
    token, session = await svc.create_preview(principal, assistant_id, f"{origin.scheme}://{origin.netloc}")
    return EmbedPreviewOut.of(session, frame_url=f"{svc.public_url}/embed/v1/frame?t={token}")


@router.post("/v1/embed/sessions", response_model=EmbedSessionOut, status_code=201)
async def create_session(body: EmbedSessionIn, authorization: str | None = Header(default=None),
                         svc: EmbedService = Depends(get_embed_service)):
    """Müşteri arka ucu çağırır (API anahtarı tarayıcıya inmesin). Belirteç tek asistan, kısa ömürlü."""
    token, session = await svc.create_session(_bearer(authorization), body.assistant.removeprefix("assistant:"),
                                              body.user_groups, body.ttl_s, body.user.id if body.user else None,
                                              body.user.name if body.user else None, body.environment)
    return EmbedSessionOut.of(session, token=token, frame_url=f"{svc.public_url}/embed/v1/frame?t={token}",
                              assistant=session.model)


@router.get("/embed/v1/frame", response_class=HTMLResponse, include_in_schema=False)
async def frame(t: str = Query(default="", max_length=100), theme: str = Query(default="auto", max_length=10),
                lang: str = Query(default="tr", max_length=5), svc: EmbedService = Depends(get_embed_service)):
    """iframe sayfası. Çerçeveleyebilecek adresler oturumdan (CSP frame-ancestors); geçersiz belirteçte
    içerik yok, yalnızca uyarı — o sayfa her yerde gösterilebilir."""
    try:
        session = await svc.session(t)
        ancestors, title = frame_ancestors(session.origins), session.assistant_name
    except AppError:
        ancestors, title = "*", ""
    csp = ("default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; "
           f"base-uri 'none'; form-action 'none'; frame-ancestors {ancestors}")
    theme = theme if theme in ("light", "dark", "auto") else "auto"
    lang = lang if lang in FRAME_TEXT else "tr"
    text = FRAME_TEXT[lang]
    html = (STATIC / "frame.html").read_text(encoding="utf-8")
    html = html.replace("{{title}}", escape(title or text["assistant"])).replace("{{theme}}", theme)
    html = html.replace("{{lang}}", lang)
    for key in ("sub", "chat", "intro", "label", "placeholder", "send"):
        html = html.replace("{{" + key + "}}", escape(text[key]))
    return HTMLResponse(html, headers={**_BASE_HEADERS, "Content-Security-Policy": csp,
                                       "Cache-Control": "no-store"})


@router.get("/embed/v1/session", response_model=EmbedSessionInfoOut)
async def session_info(authorization: str | None = Header(default=None),
                       svc: EmbedService = Depends(get_embed_service)):
    s = await svc.session(_bearer(authorization))
    return EmbedSessionInfoOut.of(s, allowed_origins=s.origins, avatar=await svc.avatar(s))


@router.post("/embed/v1/chat", response_model=EmbedChatOut)
async def chat(body: ChatIn, authorization: str | None = Header(default=None),
               svc: EmbedService = Depends(get_embed_service)):
    result = await svc.chat(_bearer(authorization), [ChatMessage(m.role, m.content) for m in body.messages],
                            _action(body))
    return EmbedChatOut.of(result, pending_action=pending_out(result.pending_action))


def _encode_event(event: ChatEvent) -> bytes:
    if isinstance(event, ChatDelta):
        payload: dict[str, Any] = {"type": "delta", "text": event.text}
    elif isinstance(event, ChatProgress):
        payload = {"type": "step", "tool": event.step.tool, "ok": event.step.ok}
    elif isinstance(event, ChatQueued):
        payload = {"type": "queued", "position": event.position}
    elif isinstance(event, ChatStatus):
        payload = {"type": "status", "text": event.text}
    else:
        payload = _done_payload(event)
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n".encode()


def _done_payload(event: ChatAnswer) -> dict[str, Any]:
    payload: dict[str, Any] = {"type": "done", "answer": event.answer, "sources": [
        {"n": s.n, "filename": s.filename, "heading_path": list(s.heading_path), "page_from": s.page_from}
        for s in event.sources]}
    # Kuru çalıştırma (yalnızca asistan önizlemesi, ADR-044): hangi yazma aracı gerçek sisteme gitmedi
    dry = [s.tool.rsplit("/", 1)[-1] for s in event.steps if s.dry_run]
    if dry:
        payload["dry_run"] = dry
    # Onay kartı ve dosyalar (ADR-046): pencerede ziyaretçi onaylar / indirir
    if event.pending_action is not None:
        p = event.pending_action
        payload["pending_action"] = {"id": str(p.id), "connection": p.connection, "tool": p.tool,
                                     "arguments": p.arguments, "expires_at": p.expires_at.isoformat(),
                                     **({"via": list(p.via)} if p.via else {}),
                                     **({"outcome_unknown_before": True} if p.outcome_unknown_before else {})}
    if event.action is not None:
        payload["action"] = {"id": str(event.action.id), "status": event.action.status}
    if event.files:
        payload["files"] = [{"id": str(f.id), "name": f.name, "size": f.size} for f in event.files]
    return payload


_TENANT_MESSAGE = {"field": "message", "issue": "tenant"}


def _error_frame(exc: AppError) -> dict[str, object]:
    """Akış ortası hata çerçevesi: kod, engelin tarafı (`side`, KSD2 K2), yazmanın sonucu (`write`, CY2) ve
    yalnızca kurumun ret metni işaretliyse (`content_blocked` + `{field: "message", issue: "tenant"}`, KYR C) `message`
    ile o işaret. Kural adı ve iç mesaj dış ziyaretçiye çıkmaz; ayrıntı yoksa `details` hiç yazılmaz."""
    frame: dict[str, object] = {"type": "error", "code": exc.code}
    tenant = exc.code == Shared.CONTENT_BLOCKED and _TENANT_MESSAGE in exc.details
    if tenant:
        frame["message"] = exc.message
    details = [d for d in exc.details if d.get("field") in ("side", "write") or (tenant and d == _TENANT_MESSAGE)]
    if details:
        frame["details"] = details
    return frame


async def _joined(first: ChatEvent, rest: AsyncIterator[ChatEvent]) -> AsyncIterator[ChatEvent]:
    yield first
    async for event in rest:
        yield event


@router.post("/embed/v1/chat/stream", response_class=StreamingResponse,
             responses={200: {"content": {"text/event-stream": {}}}})
async def chat_stream(body: ChatIn, authorization: str | None = Header(default=None),
                      svc: EmbedService = Depends(get_embed_service)):
    """Akışlı pencere sohbeti (SSE, ADR-022): delta / step / status / done / error. `done` iç kimlik taşımaz."""
    events = await svc.chat_stream(_bearer(authorization), [ChatMessage(m.role, m.content) for m in body.messages],
                                   _action(body))
    first = await anext(events)              # dış sözleşme: ilk olaydan önceki hata, ne kadar geç gelse de HTTP yanıtı
    beats = await paced(_joined(first, events))          # sonraki sessizlikte yorum satırı

    async def stream():
        try:
            async for event in beats:
                yield SILENCE if event is None else _encode_event(event)
        except AppError as exc:
            yield f"data: {json.dumps(_error_frame(exc), ensure_ascii=False)}\n\n".encode()

    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={**_BASE_HEADERS, "Cache-Control": "no-cache, no-transform",
                                      "X-Accel-Buffering": "no"})


@router.get("/embed/v1/files/{file_id}", response_class=Response,
            responses={200: {"content": {"application/octet-stream": {}}}})
async def download(file_id: UUID, authorization: str | None = Header(default=None),
                   svc: EmbedService = Depends(get_embed_service)):
    """Pencerede üretilen dosya (ADR-046): oturum belirteciyle, yalnızca bu oturumun / ziyaretçinin dosyası."""
    name, content_type, data = await svc.download(_bearer(authorization), file_id)
    ascii_name = name.encode("ascii", "replace").decode().replace('"', "_")
    return Response(content=data, media_type=content_type, headers={
        **_BASE_HEADERS, "Content-Disposition": f"attachment; filename=\"{ascii_name}\"; "
                                                f"filename*=UTF-8''{quote(name)}",
        "X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store"})


def _action(body: ChatIn) -> dict[str, Any] | None:
    return body.action.model_dump(mode="json", exclude_none=True) if body.action else None


@router.get("/embed/v1/{asset}", include_in_schema=False)
async def asset(asset: str):
    if asset not in _ASSETS:
        raise AppError("not_found", 404, "Bulunamadı")
    return Response((STATIC / asset).read_bytes(), media_type=_ASSETS[asset],
                    headers={**_BASE_HEADERS, "Cache-Control": "public, max-age=300",
                             "Cross-Origin-Resource-Policy": "cross-origin"})
