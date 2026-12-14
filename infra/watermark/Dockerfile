# syntax=docker/dockerfile:1
# Filigran servisi (SES S4b, ADR-088 eki): AudioSeal CPU'da. Paketler uv.lock'tan (yalnızca linux, torch CPU);
# ağırlıklar Hugging Face'ten sabit commit + SHA-256 ile (çalışırken ağ yok).
FROM ghcr.io/astral-sh/uv:0.12.22@sha256:f513a91fc62fe7c17567eee97230dd198e43edb8a9fbecca843714a4358fe1bc AS uv

FROM python:3.12.15-slim@sha256:a6e34c598f2467ed0e9a8d349809fcd8b5c603269512df273a0bb1784edc11b1 AS build
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --frozen --no-dev --no-install-project
# facebook/audioseal, MIT (kod + ağırlık); commit 3c19eba (2025-12-09)
ADD --checksum=sha256:7a845b5fbe9364a63a3909d8ab3fe064d13a76ae4c2e983573e08c69b7b51748 \
    https://huggingface.co/facebook/audioseal/resolve/3c19eba53390776cf2cc9ed5f6c9ac67ce72ecba/generator_base.pth \
    /app/weights/generator_base.pth
ADD --checksum=sha256:8a78e8a83584113523e161fc599fcab10fd0e94c04d2eb9d2fa1e9ec91ab69d9 \
    https://huggingface.co/facebook/audioseal/resolve/3c19eba53390776cf2cc9ed5f6c9ac67ce72ecba/detector_base.pth \
    /app/weights/detector_base.pth
COPY server.py ./

FROM python:3.12.15-slim@sha256:a6e34c598f2467ed0e9a8d349809fcd8b5c603269512df273a0bb1784edc11b1
# Debian güvenlik düzeltmeleri iki hafta önceki anlık görüntüden (§7.14, GGI; apt-get(8) -S). Valid-Until yalnızca bu
# iki komutta atlanır: sabit tarihli anlık görüntüde tazelik denetiminin amacı yok, imza ve hash doğrulaması sürer
# (apt.conf(5), snapshot.debian.org); imajın apt yapılandırmasına yazılmaz.
ARG APT_SNAPSHOT=20261125T120000Z
RUN apt-get -S "$APT_SNAPSHOT" -o Acquire::Check-Valid-Until=false update \
 && apt-get -S "$APT_SNAPSHOT" -o Acquire::Check-Valid-Until=false -y upgrade \
 && rm -rf /var/lib/apt/lists/*
RUN useradd --system --uid 10001 --no-create-home --shell /usr/sbin/nologin hisar
WORKDIR /app
COPY --from=build --chmod=a+rX /app /app
# NO_TORCH_COMPILE: AudioSeal'in kendi anahtarı — CPU imajında derleyici yok, ilk çağrıda torch.compile denemesin
ENV PATH=/app/.venv/bin:$PATH PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 NO_TORCH_COMPILE=1
USER 10001
EXPOSE 8600
CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8600", "--no-access-log"]
