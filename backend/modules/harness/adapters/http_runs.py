"""harness `Runs` sözleşmesinin HTTP uygulaması (B3; HS adım 4c): `langgraph_sdk` istemcisi agent-service'in Agent
Protocol uçlarına (`/runs/wait`, `/runs/stream`). Durumsuz koşu: thread yok, geçmişi çağıran verir.

Kimlik istek başına `Authorization` başlığıyla (portal sohbet ya da gömme anahtarı); kullanıcının gördüğü istek
kimliği agent-service'e geçer (iki servisin logu aynı referansı taşır, ADR-031). Hata, agent-service'in hata
gövdesindeki kodla `AppError` olur; servise ulaşılamazsa `assistant_unavailable`.
"""
from __future__ import annotations

from collections.abc import AsyncIterator

import httpx
from langgraph_sdk.client import LangGraphClient
from langgraph_sdk.errors import APIError, APIStatusError
from langgraph_sdk.schema import Command, StreamPart

from hisar_core.errors import REQUEST_ID_HEADER, AppError
from hisar_core.log import request_id_var
from hisar_core.org_token import org_token_headers
from modules.harness.contract import STREAM_MODES, RunContext, RunValues


class HttpRuns:
    def __init__(self, http: httpx.AsyncClient) -> None:
        """`http`: taban adresi agent-service olan istemci (süreç ömrü boyunca açık)."""
        self._runs = LangGraphClient(http).runs

    async def wait(self, key: str, assistant_id: str, messages: list[dict], context: RunContext,
                   command: Command | None = None) -> RunValues:
        try:
            return await self._runs.wait(None, assistant_id, input={"messages": messages}, context=dict(context),
                                         command=command, headers=await _headers(key))
        except httpx.HTTPStatusError as exc:             # wait: httpx hatası, gövde okunmuş
            raise _error(exc.response.status_code, _json(exc.response)) from None
        except APIStatusError as exc:
            raise _error(exc.status_code, exc.body) from None
        except (APIError, httpx.HTTPError) as exc:
            raise AppError("assistant_unavailable", 502, f"Asistan servisine ulaşılamadı: {type(exc).__name__}") \
                from None

    async def stream(self, key: str, assistant_id: str, messages: list[dict], context: RunContext,
                     command: Command | None = None) -> AsyncIterator[StreamPart]:
        try:
            async for part in self._runs.stream(None, assistant_id, input={"messages": messages},
                                                context=dict(context), command=command,
                                                stream_mode=list(STREAM_MODES), headers=await _headers(key)):
                yield part
        except APIStatusError as exc:                    # stream: akış başlamadan HTTP durumu
            raise _error(exc.status_code, exc.body) from None
        except httpx.HTTPStatusError as exc:
            raise _error(exc.response.status_code, _json(exc.response)) from None
        except (APIError, httpx.HTTPError) as exc:
            raise AppError("assistant_unavailable", 502, f"Akış kesildi: {type(exc).__name__}") from None


async def _headers(key: str) -> dict[str, str]:
    """Portal kullanıcı trafiğinde kurum belirteci de (SG F2); arka planda (oturum yok) yalnızca anahtar."""
    headers = {"Authorization": f"Bearer {key}", **(await org_token_headers())}
    if rid := request_id_var.get():
        headers[REQUEST_ID_HEADER] = rid
    return headers


def _json(response: httpx.Response) -> object:
    try:
        return response.json()
    except ValueError:
        return None


def _error(status: int, body: object) -> AppError:
    """agent-service hata gövdesi `{"error": {code, message, details}}`; okunamazsa durumla genel kod."""
    err = body.get("error") if isinstance(body, dict) else None
    if not isinstance(err, dict) or not isinstance(err.get("code"), str):
        return AppError("assistant_unavailable", 502, f"Asistan servisi HTTP {status}")
    details = [d for d in err.get("details") or () if isinstance(d, dict)] if isinstance(err.get("details"), list) \
        else []
    return AppError(err["code"], status, str(err.get("message") or ""), details)
