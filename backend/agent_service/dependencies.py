"""Bağlama: port → adaptör. Somut sınıfları bilen tek yer (docs/14)."""
import httpx
from fastapi import Depends, Request

from agent_service.adapters.limits_db import DbTenantLimits
from agent_service.adapters.litellm import LiteLLMGateway, LiteLLMKeyVerifier
from agent_service.ports import KeyVerifier, ModelGateway, TenantLimits
from agent_service.services.chat_service import ChatService, assistant_not_available

ASSISTANT_PREFIX = "assistant:"


def get_http_client(request: Request) -> httpx.AsyncClient:
    return request.app.state.http


def get_key_verifier(client: httpx.AsyncClient = Depends(get_http_client)) -> KeyVerifier:
    return LiteLLMKeyVerifier(client)


def get_model_gateway(client: httpx.AsyncClient = Depends(get_http_client)) -> ModelGateway:
    return LiteLLMGateway(client)


def get_tenant_limits(request: Request) -> TenantLimits:
    return DbTenantLimits(request.app.state.sessions, request.app.state.limit_defaults)


def get_chat_service(
    models: ModelGateway = Depends(get_model_gateway),
    limits: TenantLimits = Depends(get_tenant_limits),
) -> ChatService:
    service = ChatService(models, limits)
    service.register_prefix(ASSISTANT_PREFIX, assistant_not_available)  # 1.5: asistan çalıştırıcısı
    return service
