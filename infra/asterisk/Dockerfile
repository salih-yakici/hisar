# syntax=docker/dockerfile:1
# Telefon santrali (TEL, ADR-106): Asterisk 22.12.0 LTS, resmî kaynaktan. Resmî Docker imajı yok; topluluk imajı
# kullanılmaz (tedarik zinciri). Kaynak arşivi ve paketli pjproject SHA-256 ile sabit (pjproject'in MD5'i doğrulanmış
# Asterisk arşivinin içindeki third-party/pjproject/pjproject-2.17.tar.bz2.md5 ile aynı). Yalnızca beyaz listedeki
# modüller derlenir (menuselect --disable-all); yüklenecekler config/modules.conf'ta (autoload=no). ARI, AMI'nin
# web yüzü, CDR / CEL sürücüleri, kayıt, aktarma, kabuk, dış arama ve realtime modülleri imajda yok (S3, T4, T8).
# İmajda sır yok: parolalar, TLS anahtarı ve izin listesi çalışırken kasa okuyucu yan konteynerin tmpfs biriminden
# (/run/hisar-secrets, salt okunur) #include ile (T5; compose secrets-asterisk).
FROM debian:13.8-slim@sha256:8aa5a7bf5a1955bddbe7d74fcdd0b91ab30e74362a8b73af672b0481b35b44a0 AS build
ARG DEBIAN_FRONTEND=noninteractive
# Debian paketleri sabit tarihli anlık görüntüden (§7.14, GGI deseni; apt-get(8) -S): aynı Dockerfile her derlemede
# aynı paket sürümlerini kurar. Valid-Until yalnızca bu komutlarda atlanır: sabit tarihli anlık görüntüde tazelik
# denetiminin amacı yok, imza ve hash doğrulaması sürer (apt.conf(5), snapshot.debian.org); imajın apt yapılandırmasına
# yazılmaz. debian-slim'de CA sertifikası yok: anlık görüntü http'den (Debian'ın kendi kaynakları gibi; bütünlük
# imzalı Release'ten). apt'nin yerleşik https adresleri dizin (Host), paket (Origin) ve güvenlik (Label) için ayrı
# ayarlarla http'ye çevrilir. İki aşamada aynı tarih.
ARG APT_SNAPSHOT=20261125T120000Z
RUN s=http://snapshot.debian.org/archive \
 && apt="apt-get -S $APT_SNAPSHOT -o Acquire::Check-Valid-Until=false \
        -o Acquire::Snapshots::URI::Host::deb.debian.org=$s/@PATH@/@SNAPSHOTID@/ \
        -o Acquire::Snapshots::URI::Origin::Debian=$s/debian/@SNAPSHOTID@/ \
        -o Acquire::Snapshots::URI::Override::Label::Debian-Security=$s/debian-security/@SNAPSHOTID@/" \
 && $apt update \
 && $apt install -y --no-install-recommends build-essential pkg-config bzip2 patch \
        libedit-dev libjansson-dev libsqlite3-dev uuid-dev libxml2-dev libssl-dev libsrtp2-dev \
 && rm -rf /var/lib/apt/lists/*
ADD --checksum=sha256:f8b2ba98aac6c4ff3376bc0a2868bea6ed577ca684efb7ec739ae6e8ce6e35e2 \
    https://downloads.asterisk.org/pub/telephony/asterisk/releases/asterisk-22.12.0.tar.gz /src/asterisk.tar.gz
# Derleme sırasında ağdan indirme yok: paketli pjproject önbellekten (--with-externals-cache)
ADD --checksum=sha256:04b2eb1f0f01aa0ad1945b167171843448a51aa6b7c3e806496d434f13a112b7 \
    https://raw.githubusercontent.com/asterisk/third-party/master/pjproject/2.17/pjproject-2.17.tar.bz2 \
    /src/cache/pjproject-2.17.tar.bz2
WORKDIR /src/asterisk
# Modül beyaz listesi (config/modules.conf ile aynı küme). --disable-all ses dosyası indirmeyi ve BUILD_NATIVE'i de
# kapatır; varsayılan açık OPTIONAL_API yeniden açılır (yoksa res_pjsip yüklü olmayan res_geolocation / res_statsd ister).
ARG MODULES="res_pjproject res_pjsip res_pjsip_session res_pjsip_pubsub chan_pjsip res_pjsip_authenticator_digest \
res_pjsip_endpoint_identifier_user res_pjsip_registrar res_pjsip_sdp_rtp res_pjsip_nat res_rtp_asterisk res_srtp \
res_sorcery_config res_sorcery_memory res_sorcery_astdb res_timing_timerfd res_security_log \
res_http_websocket res_websocket_client chan_websocket app_dial pbx_config bridge_simple \
codec_ulaw codec_alaw codec_g722 codec_resample"
# --network=none: derleme ağsız; pjproject önbellekte değilse indirme denemesi de başarısız olur (WGET=/bin/false)
RUN --network=none tar -xzf /src/asterisk.tar.gz --strip-components=1 \
 && ./configure --prefix=/usr --sysconfdir=/etc --localstatedir=/var --with-pjproject-bundled \
        --with-externals-cache=/src/cache --disable-xmldoc WGET=/bin/false CURL=: \
 && make menuselect.makeopts \
 && menuselect/menuselect --disable-all --enable OPTIONAL_API $(printf -- '--enable %s ' $MODULES) menuselect.makeopts \
 && make -j"$(nproc)" \
 && make install DESTDIR=/out \
 && built=$(cd /out/usr/lib/asterisk/modules && ls | sed 's/\.so$//' | sort | tr '\n' ' ') \
 && wanted=$(printf '%s\n' $MODULES | sort | tr '\n' ' ') \
 && if [ "$built" != "$wanted" ]; then echo "modül kümesi beyaz listeden farklı: $built"; exit 1; fi

FROM debian:13.8-slim@sha256:8aa5a7bf5a1955bddbe7d74fcdd0b91ab30e74362a8b73af672b0481b35b44a0
ARG DEBIAN_FRONTEND=noninteractive
# Güvenlik düzeltmeleri ve çalışma kitaplıkları derleme aşamasıyla aynı anlık görüntüden (yukarıda)
ARG APT_SNAPSHOT=20261125T120000Z
RUN s=http://snapshot.debian.org/archive \
 && apt="apt-get -S $APT_SNAPSHOT -o Acquire::Check-Valid-Until=false \
        -o Acquire::Snapshots::URI::Host::deb.debian.org=$s/@PATH@/@SNAPSHOTID@/ \
        -o Acquire::Snapshots::URI::Origin::Debian=$s/debian/@SNAPSHOTID@/ \
        -o Acquire::Snapshots::URI::Override::Label::Debian-Security=$s/debian-security/@SNAPSHOTID@/" \
 && $apt update \
 && $apt -y upgrade \
 && $apt install -y --no-install-recommends libedit2 libjansson4 libsqlite3-0 libuuid1 libxml2 libssl3t64 libsrtp2-1 \
        libstdc++6 \
 && rm -rf /var/lib/apt/lists/* \
 && groupadd --system --gid 10001 asterisk \
 && useradd --system --uid 10001 --gid 10001 --no-create-home --shell /usr/sbin/nologin asterisk \
 # Yazılabilir yollar: astdb ve spool (birim), denetim soketi (tmpfs); /etc/asterisk kök sahipli, salt okunur (T9)
 && install -d -o 10001 -g 10001 -m 0750 /var/lib/asterisk /var/spool/asterisk /var/run/asterisk
COPY --from=build /out/usr/sbin/asterisk /usr/sbin/asterisk
COPY --from=build /out/usr/lib/libasterisk* /usr/lib/
COPY --from=build /out/usr/lib/asterisk/modules /usr/lib/asterisk/modules
COPY --chmod=a+rX config/ /etc/asterisk/
LABEL hisar.asterisk.version="22.12.0"
USER 10001:10001
# SIP yalnızca TLS (5061); RTP aralığı config/rtp.conf. HTTP, AMI ve UDP/TCP 5060 dinlenmez.
EXPOSE 5061/tcp
# -f: ön planda (konsol yok; log stdout'a, config/logger.conf). Çekirdek dökümü kapalı (-g yok, dumpcore=no).
CMD ["asterisk", "-f", "-n"]
