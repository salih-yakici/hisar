# Hisar sandbox imajı (ADR-042): kısa ömürlü, ağsız, kök değil, salt okunur kök dosya sistemi ile çalıştırılır.
# Kısıtlar imajda değil, konteyner oluşturulurken (sandbox-service) ve süzgeçli Docker vekilinde (sandbox-docker-api)
# zorunlu kılınır. Yazılabilir tek yer: /workspace ve /tmp (tmpfs).
# Sabit sürüm (digest; python:3.12-slim). Güncelleme = yeni imaj sürümü (hisar-sandbox:N).
FROM python@sha256:dddfd7e07f9d15aeeca61529320492139d21cac7f0070c00609243e51e4e0016

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl \
    PIP_NO_CACHE_DIR=1 HOME=/tmp

COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt && rm /tmp/requirements.txt \
 && useradd --uid 10001 --create-home --home-dir /home/sandbox --shell /usr/sbin/nologin sandbox \
 && mkdir -p /workspace && chown sandbox:sandbox /workspace \
 # Ağ araçları imajda yok (ağ zaten kapalı); pip kurulumu çalışma anında yapılamaz (kök salt okunur)
 && rm -rf /root/.cache

USER 10001:10001
WORKDIR /workspace
LABEL hisar-sandbox.image="1"
# Konteyner süre dolunca kendiliğinden biter (sandbox-service komutu "sleep <ttl>" ile verir)
CMD ["sleep", "60"]
