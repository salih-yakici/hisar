"""Bağlama (ANAYASA §4): yalnızca burada."""
from fastapi import Request

from sandbox_service.services.sessions import SessionService


def get_sessions(request: Request) -> SessionService:
    return request.app.state.sessions
