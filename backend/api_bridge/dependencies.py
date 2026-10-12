"""Bağlama: port → adaptör (docs/14)."""
from fastapi import Request

from api_bridge.services.bridge import BridgeService


def get_bridge_service(request: Request) -> BridgeService:
    return request.app.state.bridge
