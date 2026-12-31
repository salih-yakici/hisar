# Hisar sandbox imajı (ADR-042): kısa ömürlü, ağsız, kök değil, salt okunur kök dosya sistemi ile çalıştırılır.
# Kısıtlar imajda değil, agent-sandbox şablonunda (sandbox-service kurar; Pod Security restricted, ağ politikası)
# zorunlu kılınır. Yazılabilir tek yer: /workspace ve /tmp.
# Sabit sürüm + özet. Güncelleme = yeni imaj sürümü (hisar-sandbox:N). Paketler hash'le kilitli (requirements.txt).
FROM python:3.12.15-slim@sha256:a6e34c598f2467ed0e9a8d349809fcd8b5c603269512df273a0bb1784edc11b1

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/mpl \
    PIP_NO_CACHE_DIR=1 HOME=/tmp

# Debian güvenlik düzeltmeleri iki hafta önceki anlık görüntüden (§7.14, GGI; apt-get(8) -S). Valid-Until yalnızca bu
# üç komutta atlanır: sabit tarihli anlık görüntüde tazelik denetiminin amacı yok, imza ve hash doğrulaması sürer
# (apt.conf(5), snapshot.debian.org); imajın apt yapılandırmasına yazılmaz.
# fonts-liberation (OFL; lisansı /usr/share/doc'ta kalır): reportlab_mods.py bağlar (TPD).
ARG APT_SNAPSHOT=20261209T000000Z
RUN apt-get -S "$APT_SNAPSHOT" -o Acquire::Check-Valid-Until=false update \
 && apt-get -S "$APT_SNAPSHOT" -o Acquire::Check-Valid-Until=false -y upgrade \
 && apt-get -S "$APT_SNAPSHOT" -o Acquire::Check-Valid-Until=false -y install --no-install-recommends fonts-liberation \
 && rm -rf /var/lib/apt/lists/*

COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir --require-hashes -r /tmp/requirements.txt && rm /tmp/requirements.txt \
 && useradd --uid 10001 --create-home --home-dir /home/sandbox --shell /usr/sbin/nologin sandbox \
 && mkdir -p /workspace && chown sandbox:sandbox /workspace \
 # Ağ araçları imajda yok (ağ zaten kapalı); pip kurulumu çalışma anında yapılamaz (kök salt okunur)
 && rm -rf /root/.cache

COPY --chmod=644 reportlab_mods.py /usr/local/lib/python3.12/site-packages/reportlab_mods.py

USER 10001:10001
WORKDIR /workspace
# reportlab uyarlama modülünün ImportError'ını yutar: on iki addan biri Liberation'a bağlı değilse derleme durur
RUN python -c "import sys; from reportlab.pdfbase.pdfmetrics import getFont; \
names = 'Helvetica Helvetica-Bold Helvetica-Oblique Helvetica-BoldOblique Times-Roman Times-Bold Times-Italic \
Times-BoldItalic Courier Courier-Bold Courier-Oblique Courier-BoldOblique'.split(); \
bad = [n for n in names if 'Liberation' not in str(getFont(n).face.name)]; \
sys.exit(f'Liberation yazı tipine bağlı değil: {bad}' if bad else 0)"
LABEL hisar-sandbox.image="4"
# Kümede komut sandboxd'dir (şablon); süre claim'in ömrü
CMD ["sleep", "60"]
