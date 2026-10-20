#!/bin/sh
# gVisor (runsc) kurulumu — sandbox kümesi (k3s, sandbox-k8s) için (ANAYASA §15.27, docs/08 › Sandbox). Yalnızca
# sunucuda, root ile: make sandbox-init. Docker'a kayıt YOK ve Docker yeniden başlatılmaz: runsc k3s'in containerd'sinde
# çalışır (compose.gvisor.yml bu klasörü /opt/gvisor olarak bağlar).
#
# gVisor 2026-07'den beri çok dosyalı yayınlanır: runsc, containerd-shim-runsc-v1 ve runsc'nin yanında aradığı
# gvisor-bin/ (yardımcı ikililer). Resmî paketin sabit sürümü indirilir, özeti burada sabit (indirilen .sha512'ye
# güvenilmez), tek klasöre açılır. Sürüm yükseltmesi: GVISOR_RELEASE ve iki özet birlikte değişir.
set -eu
GVISOR_RELEASE=20261012.0
GVISOR_DIR=${GVISOR_DIR:-/opt/hisar/gvisor}
case "$(uname -m)" in
  x86_64) SHA512=9606445eed5aedfcf05310e7ccef61d994089914c6622fc82624c24d2b18db1b2210f40e40a7be27b8b7772859de7d95c501b4eba66423053c960bf671377c5e ;;
  aarch64) SHA512=2fe7425abd16ad6ca649ab9bc3d7e8e76756834d86ffcc08dbe97c82c3b7262a7d6401f23632f2b296649cc1408b560416b2ab65a4043aa123fc7b90f3a1b2e2 ;;
  *) echo "gVisor bu mimaride yok: $(uname -m)"; exit 1 ;;
esac
URL="https://storage.googleapis.com/gvisor/releases/release/${GVISOR_RELEASE}/$(uname -m)/gvisor.tar.bz2"

if [ -x "$GVISOR_DIR/runsc" ] && "$GVISOR_DIR/runsc" --version 2>/dev/null | grep -q "release-${GVISOR_RELEASE}"; then
  echo "gVisor ${GVISOR_RELEASE} zaten kurulu: $GVISOR_DIR"
  exit 0
fi
command -v curl >/dev/null && command -v bzip2 >/dev/null || { apt-get update && apt-get install -y curl bzip2; }
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
curl -fsSL -o "$TMP/gvisor.tar.bz2" "$URL"
echo "$SHA512  $TMP/gvisor.tar.bz2" | sha512sum -c - >/dev/null || { echo "gVisor özeti tutmadı: kurulmadı"; exit 1; }
mkdir -p "$TMP/x" && tar -xjf "$TMP/gvisor.tar.bz2" -C "$TMP/x"
test -x "$TMP/x/runsc" -a -x "$TMP/x/containerd-shim-runsc-v1" -a -d "$TMP/x/gvisor-bin" \
  || { echo "paket beklenen dosyaları içermiyor (runsc, shim, gvisor-bin/)"; exit 1; }
# Yerinde değiştir: önce yan klasöre, sonra adıyla (yarım kurulum kalmasın); üst klasör ilk kurulumda yok
mkdir -p "$(dirname "$GVISOR_DIR")"
rm -rf "$GVISOR_DIR.yeni" && mv "$TMP/x" "$GVISOR_DIR.yeni"
chown -R root:root "$GVISOR_DIR.yeni" && chmod -R a+rX,go-w "$GVISOR_DIR.yeni"
rm -rf "$GVISOR_DIR.eski" && { [ ! -e "$GVISOR_DIR" ] || mv "$GVISOR_DIR" "$GVISOR_DIR.eski"; }
mv "$GVISOR_DIR.yeni" "$GVISOR_DIR" && rm -rf "$GVISOR_DIR.eski"
"$GVISOR_DIR/runsc" --version | head -1
echo "gVisor hazır: $GVISOR_DIR — .env'de SANDBOX_RUNTIME_CLASS=gvisor, sonra make up-app ve make sandbox-check"
