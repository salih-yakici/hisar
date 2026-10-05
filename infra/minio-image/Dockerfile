# MinIO imajı (ADR-028): MinIO 11 Eylül 2026'da Docker Hub imajlarını kaldırdı, dl.min.io kapandı (410), quay.io
# anonim çekmeye kapalı. Resmî ikili dosyalar GitHub sürümlerinde duruyor: aynı sürüm burada indirilir, özetle
# doğrulanır (özetler MinIO'nun minisign imzasıyla doğrulanmış dosyalardan, 2026-10-05). Tutmazsa derleme durur.
# Davranış resmî imajla aynı: UBI 9 micro, ilk argümana `minio` ekleyen giriş betiği, MC_CONFIG_DIR.
# Lisans AGPL-3.0 (LICENSE-minio); değiştirilmemiş ikili, kaynak github.com/minio/minio (arşiv).
FROM registry.access.redhat.com/ubi9/ubi:9.6@sha256:dec374e05cc13ebbc0975c9f521f3db6942d27f8ccdf06b180160490eef8bdbc AS indir
ARG TARGETARCH
ARG MINIO_RELEASE=RELEASE.2025-09-07T16-13-09Z
ARG MC_RELEASE=RELEASE.2025-08-13T08-35-41Z
RUN set -eu; \
    case "$TARGETARCH" in \
      amd64) MINIO_SHA=7c5bd8512c6e966455b1d198209358b2d191c77a83ab377c4073281065fb855f; MC_SHA=01f866e9c5f9b87c2b09116fa5d7c06695b106242d829a8bb32990c00312e891 ;; \
      arm64) MINIO_SHA=5c83cd2cf151717ba0243f73e1c7802ff36e272b67144bdd7f1f7d684fd6f03d; MC_SHA=14c8c9616cfce4636add161304353244e8de383b2e2752c0e9dad01d4c27c12c ;; \
      *) echo "desteklenmeyen mimari: $TARGETARCH" >&2; exit 1 ;; \
    esac; \
    curl -fsSL -o /minio "https://github.com/minio/minio/releases/download/$MINIO_RELEASE/minio.linux-$TARGETARCH.$MINIO_RELEASE"; \
    curl -fsSL -o /mc "https://github.com/minio/mc/releases/download/$MC_RELEASE/mc.linux-$TARGETARCH.$MC_RELEASE"; \
    curl -fsSL -o /LICENSE-minio "https://raw.githubusercontent.com/minio/minio/$MINIO_RELEASE/LICENSE"; \
    echo "$MINIO_SHA  /minio" | sha256sum -c -; \
    echo "$MC_SHA  /mc" | sha256sum -c -; \
    chmod 0755 /minio /mc

FROM registry.access.redhat.com/ubi9/ubi-micro:9.6@sha256:990002083442f6a93cd3249da32ecb7c3f6be778a1bec3a73a9c17fbc40edc15
COPY --from=indir /minio /mc /usr/bin/
COPY --from=indir /LICENSE-minio /licenses/LICENSE-minio
COPY docker-entrypoint.sh /usr/bin/docker-entrypoint.sh
ENV MC_CONFIG_DIR=/tmp/.mc \
    MINIO_UPDATE_MINISIGN_PUBKEY=RWTx5Zr1tiHQLwG9keckT0c45M3AGeHD6IvimQHpyRywVWGbP1aVSGav
EXPOSE 9000
VOLUME ["/data"]
ENTRYPOINT ["/usr/bin/docker-entrypoint.sh"]
CMD ["minio"]
