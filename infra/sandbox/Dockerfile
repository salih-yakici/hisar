# Hisar sandbox imajı (ADR-042): kısa ömürlü, ağsız, kök değil, salt okunur kök dosya sistemi ile çalıştırılır.
# Kısıtlar imajda değil, konteyner oluşturulurken (sandbox-service) ve süzgeçli Docker vekilinde (sandbox-docker-api)
# zorunlu kılınır. Yazılabilir tek yer: /workspace ve /tmp (tmpfs).
# Sabit sürüm + özet. Güncelleme = yeni imaj sürümü (hisar-sandbox:N). Paketler hash'le kilitli (requirements.txt).
FROM python:3.12.15-slim@sha256:a6e34c598f2467ed0e9a8d349809fcd8b5c603269512df273a0bb1784edc11b1

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl \
    PIP_NO_CACHE_DIR=1 HOME=/tmp

COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir --require-hashes -r /tmp/requirements.txt && rm /tmp/requirements.txt \
 && useradd --uid 10001 --create-home --home-dir /home/sandbox --shell /usr/sbin/nologin sandbox \
 && mkdir -p /workspace && chown sandbox:sandbox /workspace \
 # Ağ araçları imajda yok (ağ zaten kapalı); pip kurulumu çalışma anında yapılamaz (kök salt okunur)
 && rm -rf /root/.cache

USER 10001:10001
WORKDIR /workspace
LABEL hisar-sandbox.image="2"
# Konteyner süre dolunca kendiliğinden biter (sandbox-service komutu "sleep <ttl>" ile verir)
CMD ["sleep", "60"]
