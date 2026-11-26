# syntax=docker/dockerfile:1
# voice-agent (SES S6, ADR-089 eki): Pipecat + Silero VAD + DPDFNet + CAM++ konuşmacı doğrulama (sherpa-onnx). Paketler
# uv.lock'tan; DPDFNet ve CAM++ 16 kHz modelleri sherpa-onnx sürümlerinden SHA-256 ile (çalışırken ağ yok).
FROM ghcr.io/astral-sh/uv:0.12.22@sha256:f513a91fc62fe7c17567eee97230dd198e43edb8a9fbecca843714a4358fe1bc AS uv

FROM python:3.12.15-slim@sha256:a6e34c598f2467ed0e9a8d349809fcd8b5c603269512df273a0bb1784edc11b1 AS build
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --frozen --no-dev --no-install-project
# DPDFNet (Ceva, Apache-2.0) — sherpa-onnx speech-enhancement-models sürümü
ADD --checksum=sha256:ce35d6025fc71df0ef10d1540e1b7916837bbfe5f6896deb744508d2cad487a9 \
    https://github.com/k2-fsa/sherpa-onnx/releases/download/speech-enhancement-models/dpdfnet2.onnx \
    /app/models/dpdfnet2.onnx
# 3D-Speaker CAM++ konuşmacı izi (Apache-2.0; KV, ADR-089 ek 6) — sherpa-onnx speaker-recongition-models sürümü.
# Eğitim verisi VoxCeleb1/2, CC BY 4.0 — Nagrani ve ark. 2017, Chung ve ark. 2018.
ADD --checksum=sha256:98daf9bcf1c8abf3db374fec4c27a5eda7c58705bb3f180d057b085a72a88bb5 \
    https://github.com/k2-fsa/sherpa-onnx/releases/download/speaker-recongition-models/3dspeaker_speech_campplus_sv_en_voxceleb_16k.onnx \
    /app/models/3dspeaker_speech_campplus_sv_en_voxceleb_16k.onnx
COPY agent ./agent

FROM python:3.12.15-slim@sha256:a6e34c598f2467ed0e9a8d349809fcd8b5c603269512df273a0bb1784edc11b1
RUN useradd --system --uid 10001 --no-create-home --shell /usr/sbin/nologin hisar
WORKDIR /app
COPY --from=build --chmod=a+rX /app /app
# --log-level warning: uvicorn WebSocket bağlantı satırı adresi (?t=<bilet>) INFO düzeyinde yazar; bilet loglanmaz.
# ORT_DISABLE_TELEMETRY: ONNX Runtime'ın dışarıya (Microsoft 1DS) telemetrisi kapalı — §7.11
ENV PATH=/app/.venv/bin:$PATH PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 ORT_DISABLE_TELEMETRY=1
USER 10001
EXPOSE 8700
CMD ["uvicorn", "agent.main:app", "--host", "0.0.0.0", "--port", "8700", "--no-access-log", "--log-level", "warning"]
