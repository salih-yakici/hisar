"""Servis metrikleri (ADR-016): Prometheus `/metrics`.

Konteynerde (`METRICS_PORT`) ana uygulamada rota YOK; ayrı iç portta sunulur — ters proxy
yanlış yapılandırılsa da dışarı açılamaz (3. tur Z1). Geliştirmede ana uygulamada rota.

Etiketler düşük kardinaliteli: yol yerine rota şablonu (`/users/{user_id}`), durum kodu.
Kiracı etiket DEĞİL — kiracı sayısı büyüdükçe seri patlar; kiracı kırılımı logdan.
"""
from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from fastapi import FastAPI, Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, Histogram, generate_latest, start_http_server

METRICS_PATH = "/metrics"

REQUEST_DURATION = Histogram(
    "hisar_http_request_duration_seconds",
    "HTTP istek süresi (rota şablonuna göre)",
    ["service", "method", "route", "status"],
    buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10, 30),
)


def route_template(request: Request) -> str:
    route = request.scope.get("route")
    return getattr(route, "path", None) or "unmatched"   # eşleşmeyen yol etiketi patlatmasın


def observe(service: str, request: Request, status: int, seconds: float) -> None:
    if request.url.path == METRICS_PATH:
        return
    REQUEST_DURATION.labels(service, request.method, route_template(request), str(status)).observe(seconds)


def install(app: FastAPI, port: int | None) -> None:
    """port yoksa ana uygulamada rota; varsa rota eklenmez (sunucu `serve` ile ayrı portta)."""
    if port is not None:
        return

    @app.get(METRICS_PATH, include_in_schema=False)
    async def metrics() -> Response:
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@contextmanager
def serve(port: int | None) -> Iterator[None]:
    """Uygulama ömrü boyunca ayrı metrik sunucusu (yalnızca port verilmişse)."""
    if port is None:
        yield
        return
    server, thread = start_http_server(port, addr="0.0.0.0")
    try:
        yield
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
