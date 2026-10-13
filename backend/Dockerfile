# syntax=docker/dockerfile:1
# Tek imaj, birden çok servis (docs/08 › Uygulama konteynerleri): komut hangi servisin
# çalışacağını seçer. Göç ve operatör aracı bu imajda değil (ayrı adım, ayrı sırlar — Z4).
FROM ghcr.io/astral-sh/uv:0.12.22@sha256:f513a91fc62fe7c17567eee97230dd198e43edb8a9fbecca843714a4358fe1bc AS uv

FROM python:3.12.15-slim@sha256:a6e34c598f2467ed0e9a8d349809fcd8b5c603269512df273a0bb1784edc11b1 AS build
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
# Önce yalnızca kilit dosyası: kod değişince bağımlılık katmanı yeniden kurulmaz
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --frozen --no-dev --no-install-project
COPY hisar_core ./hisar_core
COPY modules ./modules
COPY portal_api ./portal_api
COPY agent_service ./agent_service
COPY ingest_worker ./ingest_worker
COPY rag_service ./rag_service
COPY sandbox_service ./sandbox_service
COPY api_bridge ./api_bridge

FROM python:3.12.15-slim@sha256:a6e34c598f2467ed0e9a8d349809fcd8b5c603269512df273a0bb1784edc11b1
RUN useradd --system --uid 10001 --no-create-home --shell /usr/sbin/nologin hisar
WORKDIR /app
COPY --from=build /app /app
ENV PATH=/app/.venv/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    LIMITS_FILE=/etc/hisar/limits.toml \
    MODELS_FILE=/etc/hisar/models.toml
USER 10001
EXPOSE 8100 8300
# Varsayılan portal-api; agent-service compose'da komutla seçilir.
# --proxy-headers: istemci IP'si ters proxy'den (Ö6; sunucuda izinli IP traefik'e daraltılır, 1.9)
CMD ["uvicorn", "portal_api.main:app", "--host", "0.0.0.0", "--port", "8100", "--proxy-headers"]
