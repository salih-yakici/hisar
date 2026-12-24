"""`PresentationRenderer`'ın HTTP uygulaması (SM, B3): agent-service / runs-worker → docgen-service. Kurum kimliği
sözleşmede; servis ve iş belirteci taşımada (SM teslim notu 4). Geçersiz yapı (422 `deck_error`) `DeckError` olarak
yükselir (modele araç hatası, koşu sürer); öbür hatalar izin tablosuyla aktarılır."""
from __future__ import annotations

import base64
import binascii
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.json_values import as_object
from modules.docgen.adapters.http_transport import UNAVAILABLE, HttpDocgenTransport
from modules.docgen.api.deck_wire import deck_to_json
from modules.docgen.contract import Deck, DeckError, RenderedDeck

JSON = "application/json"
UNPROCESSABLE = 422


class HttpPresentationRenderer:
    def __init__(self, transport: HttpDocgenTransport) -> None:
        self._t = transport

    async def _post(self, path: str, tenant_id: UUID, deck: Deck) -> dict[str, object]:
        r = await self._t.call("POST", path, tenant_id, JSON, content=deck_to_json(deck))
        try:
            body = as_object(r.json())
        except ValueError:
            body = {}
        if r.status_code == UNPROCESSABLE and "deck_error" in body:
            error = as_object(body["deck_error"])
            raise DeckError(str(error.get("path") or ""), str(error.get("reason") or "Geçersiz sunum yapısı."))
        self._t.raise_for(r)
        return body

    async def render(self, tenant_id: UUID, deck: Deck) -> RenderedDeck:
        body = await self._post("/internal/render", tenant_id, deck)
        name, count, data = body.get("filename"), body.get("slide_count"), body.get("content_b64")
        if not isinstance(name, str) or not isinstance(count, int) or not isinstance(data, str):
            raise AppError(*UNAVAILABLE)
        try:
            content = base64.b64decode(data, validate=True)
        except (binascii.Error, ValueError):
            raise AppError(*UNAVAILABLE) from None
        return RenderedDeck(filename=name, content=content, slide_count=count)

    async def preview_html(self, tenant_id: UUID, deck: Deck) -> str:
        html = (await self._post("/internal/preview", tenant_id, deck)).get("html")
        if not isinstance(html, str):
            raise AppError(*UNAVAILABLE)
        return html
