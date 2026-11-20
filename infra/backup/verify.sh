#!/usr/bin/env bash
# Yedek doğrulama (docs/08 › Yedekleme): canlı veritabanına DOKUNMADAN, bellekteki geçici Postgres'e
# (restore-test-db) roller + her veritabanı geri yüklenir; satır sayıları ve göç sürümü manifestle, nesne deposu nesne
# sayıları ve tüm dosyaların SHA-256 özetleri karşılaştırılır. Sonunda geçici veritabanı silinir.
#
#   cd infra && make backup-verify            # en yeni yedek
#   cd infra && make backup-verify b=20261005-120000
set -euo pipefail
cd "$(dirname "$0")/.."                                   # infra/
umask 077                                                 # çözülen yedek de müşteri verisi

COMPOSE="docker compose --env-file .env -f compose.yml --profile ops"
env_get() { sed -n "s/^$1=//p" .env | tail -1; }
log() { printf '%s %s\n' "$(date +%H:%M:%S)" "$*"; }
fail() { log "BAŞARISIZ: $*"; exit 1; }
sha_check() { if command -v sha256sum >/dev/null; then sha256sum -c --quiet SHA256SUMS; else shasum -a 256 -c --quiet SHA256SUMS; fi; }

PGUSER=$(env_get POSTGRES_USER)
NAME=${1:-$(ls -1d backups/20[0-9][0-9][0-9][0-9][0-9][0-9]-* 2>/dev/null | sort | tail -1 | xargs -n1 basename 2>/dev/null)}
[ -n "$NAME" ] || fail "yedek yok (make backup)"
NAME=${NAME%.tar.gz.enc}

WORK=""
cleanup() {
  $COMPOSE rm -sfv restore-test-db >/dev/null 2>&1 || true
  if [ -n "$WORK" ]; then rm -rf "$WORK"; fi
}
trap cleanup EXIT

if [ -d "backups/$NAME" ]; then
  DIR="backups/$NAME"
elif [ -f "backups/$NAME.tar.gz.enc" ]; then
  PASSPHRASE=${BACKUP_PASSPHRASE:-$(env_get BACKUP_PASSPHRASE)}
  [ -n "$PASSPHRASE" ] || fail "şifreli yedek; .env içinde BACKUP_PASSPHRASE yok"
  WORK="backups/.dogrulama-$NAME"; mkdir -p "$WORK"
  log "şifre çözülüyor"
  BACKUP_PASSPHRASE="$PASSPHRASE" openssl enc -d -aes-256-cbc -pbkdf2 -iter 200000 -pass env:BACKUP_PASSPHRASE \
    -in "backups/$NAME.tar.gz.enc" | tar -C "$WORK" -xzf - || fail "şifre çözülemedi (parola yanlış ya da dosya bozuk)"
  DIR="$WORK/$NAME"
else
  fail "backups/$NAME bulunamadı"
fi
log "yedek: $NAME"

log "dosya özetleri (SHA-256)"
(cd "$DIR" && sha_check) || fail "özet tutmuyor: dosya bozulmuş ya da eksik"

M="$DIR/manifest.txt"
man() { sed -n "s/^$1=//p" "$M"; }

log "geçici Postgres başlatılıyor (bellekte)"
export RESTORE_TEST_PASSWORD="$(openssl rand -hex 16)"
$COMPOSE up -d restore-test-db >/dev/null 2>&1
for _ in $(seq 1 60); do
  $COMPOSE exec -T restore-test-db pg_isready -U "$PGUSER" -q >/dev/null 2>&1 && break; sleep 1
done
$COMPOSE exec -T restore-test-db pg_isready -U "$PGUSER" -q || fail "geçici Postgres açılmadı"
q() { $COMPOSE exec -T restore-test-db psql -U "$PGUSER" -At "$@"; }

log "roller"
# Süper kullanıcı rolü geçici veritabanında zaten var: "already exists" beklenir, diğer hatalar aşağıda yakalanır
q -d postgres < "$DIR/postgres/globals.sql" 2>&1 | grep -v "already exists" | grep -i "error" && fail "roller yüklenemedi" || true

for db in $(man veritabanlari); do
  log "geri yükleniyor: $db"
  $COMPOSE exec -T restore-test-db pg_restore -U "$PGUSER" --create --exit-on-error -d postgres \
    < "$DIR/postgres/$db.dump" || fail "$db geri yüklenemedi"
done

log "karşılaştırma"
ERR=0
check() {  # ad beklenen bulunan
  if [ "$2" = "$3" ]; then printf '  ✓ %-34s %s\n' "$1" "$3"; else printf '  ✗ %-34s beklenen %s, bulunan %s\n' "$1" "$2" "$3"; ERR=1; fi
}
check "göç sürümü" "$(man goc)" "$(q -d hisar -c 'select version_num from alembic_version')"
for key in $(sed -n 's/^\(satir\.[^=]*\)=.*/\1/p' "$M"); do
  db=$(echo "$key" | cut -d. -f2); t=$(echo "$key" | cut -d. -f3)
  check "$db.$t" "$(man "$key")" "$(q -d "$db" -c "select count(*) from $t")"
done
for key in $(sed -n 's/^\(nesne\.[^=]*\)=.*/\1/p' "$M"); do
  b=${key#nesne.}
  check "objectstore/$b" "$(man "$key")" "$(find "$DIR/objectstore/$b" -type f | wc -l | tr -d ' ')"
done

# Kasa görüntüsü: varlık ve boyut (açılışı ayrı tatbikat: make bao-restore-verify, kilit anahtarı emanetiyle)
if [ "$(man kasa.bayt)" != "" ] && [ "$(man kasa.bayt)" != yok ]; then
  check "kasa anlık görüntüsü (bayt)" "$(man kasa.bayt)" "$(wc -c < "$DIR/openbao.snap" 2>/dev/null | tr -d ' ')"
fi

[ "$ERR" = 0 ] || fail "sayılar tutmuyor"
log "DOĞRULANDI: $NAME geri yüklenebilir"
