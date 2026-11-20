#!/usr/bin/env bash
# Hisar yedeği (docs/08 › Yedekleme): Postgres (roller + her veritabanı ayrı, pg_dump -Fc) + nesne deposu (tüm kovalar, rc ile;
# dosya olarak) + kasanın anlık görüntüsü (OpenBao raft; kilit anahtarı olmadan açılmaz) + manifest (sayılar, göç sürümü)
# + SHA256SUMS. BACKUP_PASSPHRASE varsa tek dosyada AES-256
# şifreli (KVKK: yedekte müşteri verisi var; sunucuda zorunlu). Son BACKUP_KEEP (varsayılan 7) yedek tutulur.
#
#   cd infra && make backup            # doğrulama: make backup-verify
#
# Kapsam dışı (bilerek): Redis (oturum ve kuyruk; kuyruk süpürücü/kurtarıcıyla yeniden kurulur), Prometheus/Loki
# (saklama süreli), Grafana (panolar koddan), ClickHouse (Langfuse izleri; içerik zaten yok, ADR-005).
set -euo pipefail
cd "$(dirname "$0")/.."                                   # infra/
umask 077                                                 # yedekte müşteri verisi: yalnızca sahibi okur

COMPOSE="docker compose --env-file .env -f compose.yml"
env_get() { sed -n "s/^$1=//p" .env | tail -1; }
log() { printf '%s %s\n' "$(date +%H:%M:%S)" "$*"; }
sha() { if command -v sha256sum >/dev/null; then sha256sum "$@"; else shasum -a 256 "$@"; fi; }

PGUSER=$(env_get POSTGRES_USER)
PASSPHRASE=${BACKUP_PASSPHRASE:-$(env_get BACKUP_PASSPHRASE)}
KEEP=$(env_get BACKUP_KEEP); KEEP=${KEEP:-7}
TS=$(date +%Y%m%d-%H%M%S)
OUT="backups/$TS"
mkdir -p "$OUT/postgres" "$OUT/objectstore"
chmod 700 backups                                          # eski kurulumlar 755 açmıştı
BITTI=0
trap '[ "$BITTI" = 1 ] || { log "HATA: yedek yarım kaldı ($OUT silindi)"; rm -rf "$OUT" "backups/$TS.tar.gz.enc"; }' EXIT

psql_at() { $COMPOSE exec -T postgres psql -U "$PGUSER" -At "$@"; }

log "postgres: roller"
$COMPOSE exec -T postgres pg_dumpall -U "$PGUSER" --globals-only > "$OUT/postgres/globals.sql"

DBS=$(psql_at -c "select datname from pg_database where not datistemplate and datname <> 'postgres' order by 1")
for db in $DBS; do
  log "postgres: $db"
  $COMPOSE exec -T postgres pg_dump -U "$PGUSER" -Fc -d "$db" > "$OUT/postgres/$db.dump"
done

log "nesne deposu: tüm kovalar"
# rc (RustFS CLI): kova listesi ve nesne sayısı JSON'dan (jq imajda); liste kesikse yedek BAŞARISIZ
$COMPOSE --profile ops run --rm --no-deps --user "$(id -u):$(id -g)" backup-objectstore \
  "set -e; rc alias set k http://objectstore:9000 \"\$OBJECTSTORE_ROOT_USER\" \"\$OBJECTSTORE_ROOT_PASSWORD\" >/dev/null
   rc bucket list k/ --json | jq -r '.items[].key' > /tmp/kovalar
   while read -r b; do
     mkdir -p /backups/$TS/objectstore/\$b
     rc object list -r k/\$b --json > /tmp/liste
     [ \"\$(jq -r .truncated /tmp/liste)\" = false ] || { echo \"kesik liste: \$b\" >&2; exit 1; }
     jq -r '.items[] | select(.is_dir | not) | .key' /tmp/liste > /backups/$TS/objectstore.liste.\$b
     echo \$b >> /backups/$TS/objectstore.kaynak
     rc mirror --quiet k/\$b /backups/$TS/objectstore/\$b
   done < /tmp/kovalar" >/dev/null
# Kopyadan önce listelenen her nesne yedekte olmalı; eksik varsa ya da liste yoksa yedek BAŞARISIZ. Kopya sırasında
# yazılan nesne (Langfuse canlı yazar) fazladan gelebilir, yedeği bozmaz; manifest yedekteki gerçek sayıyı yazar
[ -s "$OUT/objectstore.kaynak" ] || { log "HATA: nesne deposu kova listesi alınamadı"; exit 1; }
: > "$OUT/objectstore.sayim"
while read -r b; do
  missing=$(comm -23 <(LC_ALL=C sort "$OUT/objectstore.liste.$b") \
    <(cd "$OUT/objectstore/$b" && find . -type f | sed 's|^\./||' | LC_ALL=C sort) | wc -l | tr -d ' ')
  [ "$missing" = 0 ] || { log "HATA: objectstore/$b kaynaktaki $missing nesne yedekte yok"; exit 1; }
  echo "$b $(find "$OUT/objectstore/$b" -type f | wc -l | tr -d ' ')" >> "$OUT/objectstore.sayim"
  rm -f "$OUT/objectstore.liste.$b"
done < "$OUT/objectstore.kaynak"

# Kasa (SG F1): kurulmuşsa anlık görüntü yedeğe girer (kök gerekmez, yerel yedek kimliği). Kasa kurulu ama görüntü
# alınamıyorsa yedek BAŞARISIZ. Görüntü backups/openbao-<zaman>.snap olarak da kalır (make bao-restore-verify onu açar);
# bunlardan da son KEEP tanesi tutulur. Kilit anahtarı yedekte YOK (emaneti çevrimdışı, docs/18).
KASA=yok
if [ -f secrets/openbao-local.json ]; then
  log "kasa: anlık görüntü"
  python3 openbao/bao_admin.py snapshot >/dev/null
  SNAP=$(ls -1t backups/openbao-*.snap | head -1)
  cp -p "$SNAP" "$OUT/openbao.snap"
  KASA=$(wc -c < "$OUT/openbao.snap" | tr -d ' ')
  ls -1t backups/openbao-*.snap | tail -n +$((KEEP + 1)) | while read -r old; do rm -f "$old"; done
else
  log "kasa kurulu değil (secrets/openbao-local.json yok): anlık görüntü atlandı"
fi

# Manifest: geri yükleme denemesi bu sayılarla karşılaştırır (süper kullanıcı RLS'e tabi değil: tüm kiracılar)
{
  echo "zaman=$TS"
  echo "git=$(git rev-parse --short HEAD 2>/dev/null || echo yok)"
  echo "veritabanlari=$(echo $DBS)"
  echo "goc=$(psql_at -d hisar -c 'select version_num from alembic_version')"
  echo "kasa.bayt=$KASA"
  for t in tenants users documents chunks assistants eval_cases audit_log; do
    echo "satir.hisar.$t=$(psql_at -d hisar -c "select count(*) from $t")"
  done
  echo "satir.keycloak.user_entity=$(psql_at -d keycloak -c 'select count(*) from user_entity')"
  while read -r b n; do echo "nesne.$b=$n"; done < "$OUT/objectstore.sayim"
} > "$OUT/manifest.txt"

(cd "$OUT" && find . -type f ! -name SHA256SUMS | sort | while read -r f; do sha "$f"; done > SHA256SUMS)

if [ -n "$PASSPHRASE" ]; then
  log "şifreleniyor (AES-256, BACKUP_PASSPHRASE)"
  tar -C backups -czf - "$TS" \
    | BACKUP_PASSPHRASE="$PASSPHRASE" openssl enc -aes-256-cbc -pbkdf2 -iter 200000 -salt -pass env:BACKUP_PASSPHRASE \
    > "backups/$TS.tar.gz.enc"
  rm -rf "$OUT"
  RESULT="backups/$TS.tar.gz.enc"
else
  log "UYARI: BACKUP_PASSPHRASE yok — yedek ŞİFRESİZ (yalnızca yerel geliştirme; sunucuda zorunlu)"
  RESULT="$OUT"
fi

# Saklama: en yeni KEEP yedek kalır (klasör ya da .enc)
ALL=$(ls -1d backups/20[0-9][0-9][0-9][0-9][0-9][0-9]-* 2>/dev/null | sort)
COUNT=$(echo "$ALL" | grep -c . || true)
if [ "$COUNT" -gt "$KEEP" ]; then
  echo "$ALL" | head -n $((COUNT - KEEP)) | while read -r old; do log "eski yedek siliniyor: $old"; rm -rf "$old"; done
fi

BITTI=1
log "tamam: $RESULT ($(du -sh "$RESULT" | cut -f1))"
