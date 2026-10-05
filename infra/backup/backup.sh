#!/usr/bin/env bash
# Hisar yedeği (docs/08 › Yedekleme): Postgres (roller + her veritabanı ayrı, pg_dump -Fc) + MinIO (tüm kovalar,
# dosya olarak) + manifest (sayılar, göç sürümü) + SHA256SUMS. BACKUP_PASSPHRASE varsa tek dosyada AES-256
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
mkdir -p "$OUT/postgres" "$OUT/minio"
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

log "minio: tüm kovalar"
# MinIO imajında awk/sed/grep/find yok: kova adı kabuk ifadesiyle (satır sonundaki "ad/")
$COMPOSE --profile ops run --rm --no-deps --user "$(id -u):$(id -g)" backup-objectstore \
  "set -e; mc alias set l http://objectstore:9000 \"\$MINIO_ROOT_USER\" \"\$MINIO_ROOT_PASSWORD\" >/dev/null
   mc ls l > /tmp/kovalar
   while read -r satir; do
     b=\${satir##* }; b=\${b%/}
     mkdir -p /backups/$TS/minio/\$b
     mc mirror --quiet l/\$b /backups/$TS/minio/\$b
     echo \"\$b \$(mc ls --recursive l/\$b | wc -l)\" >> /backups/$TS/minio.kaynak
   done < /tmp/kovalar" >/dev/null
# Kaynaktaki nesne sayısı = kopyalanan dosya sayısı; sayaç yoksa ya da tutmazsa yedek BAŞARISIZ
[ -s "$OUT/minio.kaynak" ] || { log "HATA: MinIO kova listesi alınamadı"; exit 1; }
while read -r b n; do
  got=$(find "$OUT/minio/$b" -type f | wc -l | tr -d ' ')
  [ "$got" = "$n" ] || { log "HATA: minio/$b kaynakta $n nesne, yedekte $got"; exit 1; }
done < "$OUT/minio.kaynak"

# Manifest: geri yükleme denemesi bu sayılarla karşılaştırır (süper kullanıcı RLS'e tabi değil: tüm kiracılar)
{
  echo "zaman=$TS"
  echo "git=$(git rev-parse --short HEAD 2>/dev/null || echo yok)"
  echo "veritabanlari=$(echo $DBS)"
  echo "goc=$(psql_at -d hisar -c 'select version_num from alembic_version')"
  for t in tenants users documents chunks assistants eval_cases audit_log; do
    echo "satir.hisar.$t=$(psql_at -d hisar -c "select count(*) from $t")"
  done
  echo "satir.keycloak.user_entity=$(psql_at -d keycloak -c 'select count(*) from user_entity')"
  while read -r b n; do echo "nesne.$b=$n"; done < "$OUT/minio.kaynak"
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
