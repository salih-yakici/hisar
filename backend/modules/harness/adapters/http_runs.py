"""harness `Runs` sözleşmesinin HTTP uygulaması (B3; HS adım 4c): `langgraph_sdk` istemcisi agent-service'in Agent
Protocol uçlarına (`/runs/wait`, `/runs/stream`). Durumsuz koşu: thread yok, geçmişi çağıran verir.

Kimlik istek başına `Authorization` başlığıyla (portal sohbet ya da gömme anahtarı); kullanıcının gördüğü istek
kimliği agent-service'e geçer (iki servisin logu aynı referansı taşır, ADR-031). Hata, agent-service'in hata
gövdesindeki kodla ve izin tablosundaki durumla `AppError` olur (ADR-095); tanınmayan kod, 5xx ya da servise
ulaşılamazsa `assistant_unavailable`.
"""
from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from typing import TypedDict, cast

import httpx
from langgraph_sdk.client import LangGraphClient
from langgraph_sdk.errors import APIError, APIStatusError
from langgraph_sdk.schema import Command, StreamPart

from hisar_core.errors import REQUEST_ID_HEADER, AppError, relay
from hisar_core.log import request_id_var
from hisar_core.org_token import org_token_headers
from modules.harness.contract import STREAM_MODES, RunContext, RunValues

# agent-service'in koşu başlamadan dönebildiği, aktarılan kodlar (ADR-095 aktarım kuralı; Agent Protocol ve /v1/runs);
# gerisi assistant_unavailable 502
AGENT_ERRORS = {
    "assistant_not_found": 404, "not_found": 404, "invalid_api_key": 401, "missing_api_key": 401,
    "key_not_bound_to_tenant": 403, "tenant_not_active": 403, "forbidden": 403, "model_not_allowed": 403,
    "agent_busy": 429, "quota_exceeded": 429, "rate_limited": 429, "budget_exceeded": 429,
    "request_token_limit_exceeded": 400, "content_blocked": 400, "context_too_long": 400, "gateway_rejected": 400,
    "validation_error": 422, "config_invalid": 422, "assistant_archived": 409, "installation_needs_config": 409,
    "mcp_action_not_found": 404, "mcp_action_expired": 410, "mcp_action_decided": 409,
    "background_run_limit": 429, "run_not_found": 404, "run_not_waiting": 409,      # /v1/runs (görev koşusu)
}


class _RunInput(TypedDict):
    messages: list[dict]


class HttpRuns:
    def __init__(self, http: httpx.AsyncClient) -> None:
        """`http`: taban adresi agent-service olan istemci (süreç ömrü boyunca açık)."""
        self._runs = LangGraphClient(http).runs

    async def wait(self, key: str, assistant_id: str, messages: list[dict], context: RunContext,
                   command: Command | None = None) -> RunValues:
        try:
            out = await self._runs.wait(None, assistant_id, input=_RunInput(messages=messages), context=context,
                                        command=command, headers=await _headers(key))
        except httpx.HTTPStatusError as exc:             # wait: httpx hatası (APIStatusError da), gövde okunmuş
            raise _error(exc.response.status_code, _json(exc.response)) from None
        except (APIError, httpx.HTTPError) as exc:
            raise AppError("assistant_unavailable", 502, f"Asistan servisine ulaşılamadı: {type(exc).__name__}") \
                from None
        if not isinstance(out, dict):                    # durumsuz koşunun son durumu tek nesnedir
            raise AppError("assistant_unavailable", 502, "Asistan servisinin yanıtı beklenmeyen biçimde")
        return RunValues(**out)

    async def stream(self, key: str, assistant_id: str, messages: list[dict], context: RunContext,
                     command: Command | None = None) -> AsyncIterator[StreamPart]:
        try:
            # langgraph-sdk 0.4.6: durumsuz (`thread_id=None`) `stream` aşırı yüklemesinde `context` yazılmamış;
            # uygulama imzası alır (dış kütüphane tip sınırı)
            stream = cast(Callable[..., AsyncIterator[StreamPart]], self._runs.stream)
            async for part in stream(None, assistant_id, input=_RunInput(messages=messages), context=context,
                                     command=command, stream_mode=list(STREAM_MODES), headers=await _headers(key)):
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
    """agent-service hata gövdesi `{"error": {code, message, details}}` → aktarım kuralı (izin tablosu)."""
    return relay(status, body, "assistant_unavailable", AGENT_ERRORS)
