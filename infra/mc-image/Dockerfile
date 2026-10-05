# MinIO istemcisi `mc` (ADR-028): nesne deposu kurulumu (kova, kullanıcı, IAM politikası) ve yedekleme (`mc mirror`).
# Depo artık RustFS (MinIO arayüzüyle uyumlu, `mc admin` dahil — ölçüldü). MinIO Docker Hub'dan kaldırıldı:
# resmî ikili GitHub sürümünden indirilir, özetle doğrulanır (özet MinIO'nun minisign imzasıyla doğrulanmış
# dosyadan, 2026-10-05); tutmazsa derleme durur. Lisans AGPL-3.0, değiştirilmemiş ikili (yalnızca istemci).
FROM registry.access.redhat.com/ubi9/ubi:9.6@sha256:dec374e05cc13ebbc0975c9f521f3db6942d27f8ccdf06b180160490eef8bdbc AS indir
ARG TARGETARCH
ARG MC_RELEASE=RELEASE.2025-08-13T08-35-41Z
RUN set -eu; \
    case "$TARGETARCH" in \
      amd64) MC_SHA=01f866e9c5f9b87c2b09116fa5d7c06695b106242d829a8bb32990c00312e891 ;; \
      arm64) MC_SHA=14c8c9616cfce4636add161304353244e8de383b2e2752c0e9dad01d4c27c12c ;; \
      *) echo "desteklenmeyen mimari: $TARGETARCH" >&2; exit 1 ;; \
    esac; \
    curl -fsSL -o /mc "https://github.com/minio/mc/releases/download/$MC_RELEASE/mc.linux-$TARGETARCH.$MC_RELEASE"; \
    curl -fsSL -o /LICENSE-mc "https://raw.githubusercontent.com/minio/mc/$MC_RELEASE/LICENSE"; \
    echo "$MC_SHA  /mc" | sha256sum -c -; \
    chmod 0755 /mc

FROM registry.access.redhat.com/ubi9/ubi-micro:9.6@sha256:990002083442f6a93cd3249da32ecb7c3f6be778a1bec3a73a9c17fbc40edc15
COPY --from=indir /mc /usr/bin/mc
COPY --from=indir /LICENSE-mc /licenses/LICENSE-mc
ENV MC_CONFIG_DIR=/tmp/.mc
ENTRYPOINT ["/bin/sh", "-c"]
