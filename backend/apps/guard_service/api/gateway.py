"""Geçit koruma ucu (KS): LiteLLM 1.103.11 Generic Guardrail API'nin çağırdığı `POST /beta/litellm_basic_guardrail_api`
(`hisar-koruma`, `hisar-koruma-anlam` ve `hisar-koruma-yonlendir`). Kimlik `x-api-key` (`GUARD_GATEWAY_SECRET`); ince
router, karar `GatewayService`'te. İstek / yanıt biçimi LiteLLM kaynak tiplerinden (`GenericGuardrailAPIRequest`,
`GenericGuardrailAPIResponse`); bilinmeyen alanlar yok sayılır, `images` resim kuralı için okunur (GR). Bilinmeyen
ya da eksik aşama kural katmanına düşer.
Yönlendirmede yanıt `structured_messages` taşır (KYR). Gövde loglanmaz."""
from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Depends, Header, Request
from pydantic import BaseModel, ConfigDict

from hisar_core.errors import AppError
from hisar_core.headers import GUARD_TOKEN_HEADER, LEGACY_GUARD_TOKEN_HEADER
from hisar_core.service_token import match_service_token
from modules.guard.contract import Side
from modules.guard.services.gateway import GatewayAnswer, GatewayCall, GatewayService, Stage

router = APIRouter()
GATEWAY_PATH = "/beta/litellm_basic_guardrail_api"
_SIDES = {"request": Side.INPUT, "response": Side.OUTPUT}


class GuardrailMetadata(BaseModel):
    model_config = ConfigDict(extra="ignore")
    user_api_key_team_id: str | None = None
    user_api_key_hash: str | None = None


class GuardrailRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    input_type: Literal["request", "response"]
    litellm_call_id: str | None = None
    texts: list[str] | None = None
    structured_messages: list[dict[str, Any]] | None = None
    images: list[Any] | None = None             # resim adresleri (GR geçit kuralı; biçim domain/images.py'de)
    tool_calls: list[dict[str, Any]] | None = None
    request_data: GuardrailMetadata = GuardrailMetadata()
    request_headers: dict[str, str] | None = None
    additional_provider_specific_params: dict[str, Any] | None = None


async def require_gateway(request: Request, x_api_key: str = Header("")) -> None:
    if match_service_token(x_api_key, {"litellm": request.app.state.gateway_secrets}) is None:
        raise AppError("not_authenticated", 401, "Koruma ucu anahtarı geçersiz")


def _header(headers: dict[str, str] | None, name: str) -> str | None:
    """LiteLLM izinli başlığın değerini aynen, diğerlerini `[present]` olarak iletir (`extra_headers`)."""
    value = next((v for k, v in (headers or {}).items() if k.lower() == name), None)
    return value if value and value != "[present]" else None


def _guard_token(headers: dict[str, str] | None) -> str | None:
    """Koruma belirteci: önce yeni ad, yoksa geçiş adı (ADR-104 Ek 5). Doğrulama ikisinde de aynı (`GatewayService`)."""
    return _header(headers, GUARD_TOKEN_HEADER) or _header(headers, LEGACY_GUARD_TOKEN_HEADER)


def to_call(body: GuardrailRequest) -> GatewayCall:
    stage = (body.additional_provider_specific_params or {}).get("stage")
    return GatewayCall(_SIDES[body.input_type], next((s for s in Stage if s == stage), Stage.RULES),
                       tuple(body.texts or ()), tuple(body.structured_messages) if body.structured_messages else None,
                       tuple(body.tool_calls or ()), body.litellm_call_id, body.request_data.user_api_key_team_id,
                       body.request_data.user_api_key_hash, _guard_token(body.request_headers),
                       tuple(body.images or ()))


def to_response(answer: GatewayAnswer) -> dict[str, object]:
    out: dict[str, object] = {"action": answer.action.value}
    if answer.texts is not None:
        out["texts"] = list(answer.texts)
    if answer.holdback is not None:
        out["stream_holdback_chars"] = list(answer.holdback)
    if answer.blocked_reason is not None:
        out["blocked_reason"] = answer.blocked_reason
    if answer.structured_messages is not None:
        out["structured_messages"] = list(answer.structured_messages)
    return out


def get_gateway(request: Request) -> GatewayService:
    return request.app.state.services.gateway


@router.post(GATEWAY_PATH, dependencies=[Depends(require_gateway)])
async def check(body: GuardrailRequest, svc: GatewayService = Depends(get_gateway)) -> dict[str, object]:
    return to_response(await svc.check(to_call(body)))
