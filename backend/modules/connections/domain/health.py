"""Bağlantı sağlığı (ARC): bir yanıtın ya da hatanın hangi duruma çevrildiği ve hangi ucun denetlenebildiği. Saf; portal
ve köprü aynı kuralı kullanır. Neden yalnızca kısa koddur, ham hata metni taşınmaz."""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import replace
from enum import StrEnum
from http import HTTPStatus
from typing import Any

from modules.connections.contract import (
    ConnectionKind,
    ConnectionStatus,
    Health,
    HealthSource,
    HealthStatus,
    McpConnection,
    OperationKind,
    ProvisionStatus,
)
from modules.connections.domain.api_tools import Operation


class HealthReason(StrEnum):
    REJECTED = "rejected"                    # 401 / 403: kimlik kabul edilmedi
    SERVER_ERROR = "server_error"            # 5xx ya da sözleşme dışı yanıt
    TIMEOUT = "timeout"
    CONNECT_FAILED = "connect_failed"
    EXAMPLE_REJECTED = "example_rejected"    # sistem cevap verdi ama örnek değeri kabul etmedi
    EXAMPLE_MISSING = "example_missing"      # zorunlu değerin örneği yok: çağrı yapılmadı
    EXAMPLE_INVALID = "example_invalid"      # örnekle istek kurulamadı: çağrı yapılmadı


# Kötüden iyiye: REST bağlantısının durumu denenmiş uçlarının en kötüsü
_WORST_FIRST = (HealthStatus.UNREACHABLE, HealthStatus.AUTH_FAILED, HealthStatus.SLOW, HealthStatus.OK)
# LiteLLM `server_outcomes` → durum. Listede olmayan (`internal`, tanınmayan) geçidin kendi hatasıdır: durum söylemez
_GATEWAY = {"auth_required": (HealthStatus.AUTH_FAILED, HealthReason.REJECTED),
            "forbidden": (HealthStatus.AUTH_FAILED, HealthReason.REJECTED),
            "timeout": (HealthStatus.UNREACHABLE, HealthReason.TIMEOUT),
            "unreachable": (HealthStatus.UNREACHABLE, HealthReason.CONNECT_FAILED),
            "upstream_error": (HealthStatus.UNREACHABLE, HealthReason.SERVER_ERROR)}
_FAILURES = {"api_timeout": HealthReason.TIMEOUT, "api_unreachable": HealthReason.CONNECT_FAILED}


def active(connection: McpConnection) -> bool:
    """Onaylı ve kurulu: onaysız adrese denetim isteği gitmez (ADR-021)."""
    return (connection.status, connection.provision_status) == (ConnectionStatus.APPROVED, ProvisionStatus.READY)


def checkable(op: Operation) -> bool:
    """Denetim yalnızca okuyan GET ucunu çağırır: daraltılmış GET ve HEAD denetlenmez."""
    return op.kind == OperationKind.READ and op.method == "get"


def missing_example(op: Operation) -> bool:
    return op.body_required or any(p.required and p.example in (None, "") for p in op.params)


def samples(op: Operation) -> dict[str, Any]:
    return {p.name: p.example for p in op.params if p.example is not None}


def answered(latency_ms: int, slow_ms: int, source: HealthSource | None = None) -> Health:
    return Health(HealthStatus.SLOW if latency_ms > slow_ms else HealthStatus.OK, None, latency_ms, source=source)


def of_response(status: int, latency_ms: int, slow_ms: int, source: HealthSource) -> Health | None:
    """None: yanıt sistemin sağlığını söylemez (öteki 3xx / 4xx)."""
    if HTTPStatus.OK <= status < HTTPStatus.MULTIPLE_CHOICES:
        return answered(latency_ms, slow_ms, source)
    if status in (HTTPStatus.UNAUTHORIZED, HTTPStatus.FORBIDDEN):
        return Health(HealthStatus.AUTH_FAILED, HealthReason.REJECTED, latency_ms, source=source)
    if status >= HTTPStatus.INTERNAL_SERVER_ERROR:
        return Health(HealthStatus.UNREACHABLE, HealthReason.SERVER_ERROR, latency_ms, source=source)
    return None


def of_failure(code: str, latency_ms: int, source: HealthSource) -> Health | None:
    """Yanıt alınamayan çağrı (`ApiCaller` hata kodu); None: istek hiç gitmedi."""
    reason = _FAILURES.get(code)
    return Health(HealthStatus.UNREACHABLE, reason, latency_ms, source=source) if reason else None


def of_gateway(outcome: str, latency_ms: int, slow_ms: int) -> Health | None:
    """Geçidin sunucu için bildirdiği sonuç; None: geçidin kendi hatası, kayıt değişmez."""
    if outcome in ("ok", "success"):
        return answered(latency_ms, slow_ms)
    known = _GATEWAY.get(outcome)
    return Health(known[0], known[1], latency_ms) if known else None


def worst(seen: Iterable[Health]) -> Health:
    tried = [h for h in seen if h.status in _WORST_FIRST]
    return min(tried, key=lambda h: _WORST_FIRST.index(h.status), default=Health())


def with_operations(connection: McpConnection, seen: Iterable[Health]) -> McpConnection:
    """REST bağlantısı: uç sayısı ve uçlarından türetilen durum."""
    if connection.kind != ConnectionKind.API:
        return connection
    listed = list(seen)
    return replace(connection, health=worst(listed), operation_count=len(listed))
