# shellcheck shell=bash
# Sunucu betiklerinin ortak parçaları (uretim-gecis.sh, guncelle.sh, on-kontrol.sh): `source` edilir, $INFRA'da.
# Değerler ekrana yalnızca `show` ile ve yalnızca gizli olmayanlar için yazılır.
APP_IP=172.16.225.10
GPU_IP=172.16.225.20
DOMAIN=bulutpark.com
PORTAL=hisarportal.$DOMAIN
API=hisarapi.$DOMAIN
OPS=hisarops.$DOMAIN
GIRIS=hisargiris.$DOMAIN

adim() { echo; echo "=================== $* ==================="; }
ask() {  # değişken soru [varsayılan]
  local v; read -r -p "$2${3:+ [$3]}: " v; printf -v "$1" '%s' "${v:-${3:-}}"
}
ask_secret() { local v; read -r -s -p "$2: " v; echo; printf -v "$1" '%s' "$v"; }
set_env() {  # .env'de anahtarı değiştir ya da ekle (değer özel karakter içerebilir; ekrana basılmaz)
  KEY="$1" VAL="$2" python3 - <<'PY'
import os, re
from pathlib import Path
p = Path(".env"); key, val = os.environ["KEY"], os.environ["VAL"]
# Compose .env: boşluktan sonraki # yorum sayılır, $ değişken açılır. Böyle bir değer tek tırnağa alınır
# (Compose tek tırnakta hiçbir şeyi yorumlamaz); tek tırnağın kendisi orada kaçışsız yazılamaz.
if re.search(r"""[\s#$"'\\`]""", val):
    if "'" in val:
        raise SystemExit(f"HATA: {key} tek tırnak (') içeremez; değeri değiştirip yeniden çalıştır")
    val = f"'{val}'"
lines = p.read_text(encoding="utf-8").splitlines()
pat = re.compile(rf"^{re.escape(key)}=")
hit = [i for i, l in enumerate(lines) if pat.match(l)]
if hit:
    lines[hit[-1]] = f"{key}={val}"
    for i in reversed(hit[:-1]): del lines[i]
else:
    lines.append(f"{key}={val}")
p.write_text("\n".join(lines) + "\n", encoding="utf-8")
PY
}
show() { echo "  $1=$2"; set_env "$1" "$2"; }

dc() { docker compose --env-file .env -f compose.yml "$@"; }

bekle_keycloak() {  # üretim kipinde Keycloak'ın açılışı birkaç dakika sürebilir
  echo -n "  Keycloak bekleniyor"
  for _ in $(seq 1 60); do
    dc ps keycloak --format '{{.Status}}' | grep -q '(healthy)' && break
    echo -n "."; sleep 5
  done; echo
}

kontroller() {  # sunucunun kendisinden; staging sertifikasında da çalışsın diye -k
  set +e
  adim "Kontroller"
  c() { curl -sk -o /dev/null -w '%{http_code}' --resolve "$1:443:$APP_IP" "https://$1$2"; }
  echo "  http → https     : $(curl -s -o /dev/null -w '%{http_code} %{redirect_url}' --resolve "$PORTAL:80:$APP_IP" "http://$PORTAL/")"
  echo "  portal           : $(c $PORTAL /)   (200)"
  echo "  HSTS             : $(curl -skI --resolve "$PORTAL:443:$APP_IP" "https://$PORTAL/" | grep -i strict-transport | tr -d '\r')"
  echo "  API anahtarsız   : $(c $API /v1/models)   (401)"
  echo "  giriş sayfası    : $(c $GIRIS /realms/hisar/.well-known/openid-configuration)   (200)"
  echo "  Keycloak yönetimi: $(c $GIRIS /admin/)   (403)"
  echo "  master realm     : $(c $GIRIS /realms/master/.well-known/openid-configuration)   (403)"
  echo "  operatör konsolu : $(c $OPS /)   (200)"
  echo "  sertifika        : $(echo | openssl s_client -connect $APP_IP:443 -servername $PORTAL 2>/dev/null | openssl x509 -noout -issuer 2>/dev/null)"
  adim "Sağlıksız konteynerler (boşsa hepsi iyi)"
  dc --profile app --profile monitoring --profile observability ps -a --format '{{.Service}} {{.Status}}' \
    | grep -v -E 'healthy\)|Up [0-9]+ (seconds|minutes|hours)$|Exited \(0\)'
  set -e
}
