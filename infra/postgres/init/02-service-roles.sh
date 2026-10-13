#!/bin/bash
# Altyapı servislerine süper kullanıcı OLMAYAN, yalnızca kendi veritabanının sahibi rol (security Z5).
#
# Keycloak / LiteLLM / Langfuse'dan birinde açık bulunursa saldırgan yalnızca o
# servisin veritabanını görür; hisar (kiracı verisi) veritabanına bağlanamaz bile.
#
# İdempotent: ilk açılışta init olarak çalışır; var olan kurulumda `make db-service-roles`
# ile tekrar çalıştırılır — rolleri oluşturur/parolayı günceller, var olan tüm nesnelerin
# sahipliğini devreder (veri kaybı yok).
set -euo pipefail

: "${KC_DB_PASSWORD:?}" "${LITELLM_DB_PASSWORD:?}" "${LANGFUSE_DB_PASSWORD:?}"
PSQL=(psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --no-psqlrc -q)

declare -A ROLE_OF=([keycloak]=kc_user [litellm]=litellm_user [langfuse]=langfuse_user)
declare -A PW_OF=([keycloak]="$KC_DB_PASSWORD" [litellm]="$LITELLM_DB_PASSWORD"
                  [langfuse]="$LANGFUSE_DB_PASSWORD")

for db in keycloak litellm langfuse; do
  role="${ROLE_OF[$db]}"
  "${PSQL[@]}" --dbname postgres -v role="$role" -v pw="${PW_OF[$db]}" -v db="$db" <<'EOSQL'
SELECT format('CREATE ROLE %I LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS', :'role')
  WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = :'role') \gexec
SELECT format('ALTER ROLE %I WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS PASSWORD %L', :'role', :'pw') \gexec
SELECT format('CREATE DATABASE %I OWNER %I', :'db', :'role')
  WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = :'db') \gexec
SELECT format('ALTER DATABASE %I OWNER TO %I', :'db', :'role') \gexec
SELECT format('REVOKE ALL ON DATABASE %I FROM PUBLIC', :'db') \gexec
SELECT format('GRANT CONNECT, TEMPORARY ON DATABASE %I TO %I', :'db', :'role') \gexec
EOSQL

  # Var olan nesnelerin sahipliği (servis bugüne kadar süper kullanıcıyla oluşturdu)
  "${PSQL[@]}" --dbname "$db" -v role="$role" <<'EOSQL'
SELECT format('ALTER SCHEMA public OWNER TO %I', :'role') \gexec
-- tablolar (bağlı sıralar tabloyla birlikte geçer), görünümler
SELECT format('ALTER TABLE public.%I OWNER TO %I', c.relname, :'role')
  FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
 WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p', 'v', 'm', 'f')
   AND pg_get_userbyid(c.relowner) <> :'role' \gexec
-- tabloya bağlı olmayan sıralar
SELECT format('ALTER SEQUENCE public.%I OWNER TO %I', c.relname, :'role')
  FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
 WHERE n.nspname = 'public' AND c.relkind = 'S' AND pg_get_userbyid(c.relowner) <> :'role'
   AND NOT EXISTS (SELECT FROM pg_depend d WHERE d.objid = c.oid AND d.deptype IN ('a', 'i')) \gexec
-- Prisma enum'ları ve diğer kullanıcı tipleri
SELECT format('ALTER TYPE public.%I OWNER TO %I', t.typname, :'role')
  FROM pg_type t JOIN pg_namespace n ON n.oid = t.typnamespace
 WHERE n.nspname = 'public' AND t.typtype IN ('e', 'd', 'c') AND pg_get_userbyid(t.typowner) <> :'role'
   AND NOT EXISTS (SELECT FROM pg_class c WHERE c.reltype = t.oid) \gexec
SELECT format('ALTER ROUTINE %s OWNER TO %I', p.oid::regprocedure, :'role')
  FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
 WHERE n.nspname = 'public' AND pg_get_userbyid(p.proowner) <> :'role'
   AND NOT EXISTS (SELECT FROM pg_depend d WHERE d.objid = p.oid AND d.deptype = 'e') \gexec
EOSQL
done

# Operatör aracı rolü (security 2. tur Ö3): yalnızca tenant_directory okur (göç 0007 yetki verir).
# hisar_ro'dan farkı: kiracı tablolarına hiç SELECT yetkisi yok, app.tenant_id ayarlasa da göremez.
: "${HISAR_OPS_PASSWORD:?}"
"${PSQL[@]}" --dbname postgres -v pw="$HISAR_OPS_PASSWORD" <<'EOSQL'
SELECT 'CREATE ROLE hisar_ops LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS'
  WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'hisar_ops') \gexec
SELECT format('ALTER ROLE hisar_ops WITH LOGIN NOBYPASSRLS PASSWORD %L', :'pw') \gexec
EOSQL

# İzleme rolü (ADR-016): postgres-exporter. pg_monitor = istatistik görünümleri; hisar
# veritabanına CONNECT yok (aşağıda yalnızca hisar rollerine verilir) → tablo okuyamaz.
# DİKKAT (3. tur Ö1): pg_read_all_stats ile pg_stat_activity.query küme genelinde görünür.
# Uygulama sorguları parametreli (değer metinde yok); LiteLLM/Keycloak sorgularında literal
# olabilir. Exporter'ın varsayılan kolektörleri sorgu metnini dışa aktarmaz — risk kabul edildi.
: "${MONITOR_DB_PASSWORD:?}"
"${PSQL[@]}" --dbname postgres -v pw="$MONITOR_DB_PASSWORD" <<'EOSQL'
SELECT 'CREATE ROLE hisar_monitor LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS'
  WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'hisar_monitor') \gexec
SELECT format('ALTER ROLE hisar_monitor WITH LOGIN NOBYPASSRLS PASSWORD %L', :'pw') \gexec
GRANT pg_monitor TO hisar_monitor;
EOSQL

# Kiracı verisinin olduğu veritabanı: yalnızca hisar rolleri bağlanabilir
"${PSQL[@]}" --dbname postgres -v appdb="$POSTGRES_DB" <<'EOSQL'
SELECT format('REVOKE ALL ON DATABASE %I FROM PUBLIC', :'appdb') \gexec
SELECT format('GRANT CONNECT ON DATABASE %I TO hisar_owner, hisar_app, hisar_ro, hisar_ops', :'appdb') \gexec
EOSQL

# DBOS şeması (ANAYASA §2 altyapı tabloları): sahibi hisar_owner; tabloları `make migrate` DBOS'un göç aracıyla kurar
"${PSQL[@]}" --dbname "$POSTGRES_DB" <<'EOSQL'
CREATE SCHEMA IF NOT EXISTS dbos AUTHORIZATION hisar_owner;
EOSQL
echo "servis rolleri hazır: ${ROLE_OF[*]}"
