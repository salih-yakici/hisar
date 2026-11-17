#!/bin/bash
# ADR-010: üç rol. Uygulama tablo sahibi DEĞİL, RLS'i atlayamaz.
# SG F1 (TL 2026-11-17): hisar_app GİRİŞ YAPMAZ — yalnızca uygulamanın yetki şablonu (göçler ona verir, modül rolleri
# ondan kopyalar; servisler kasanın geçici kullanıcılarıyla bağlanır). HISAR_APP_PASSWORD yalnızca test kapsayıcısında
# verilir (tests/fixtures/db.py); sunucuda yoktur.
# Yalnızca boş volume'da (ilk init) çalışır. Parola değişikliği → ALTER ROLE elle
# veya `make clean` sonrası yeniden init.
set -euo pipefail

: "${HISAR_OWNER_PASSWORD:?}" "${HISAR_RO_PASSWORD:?}"

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
  -v owner_pw="$HISAR_OWNER_PASSWORD" \
  -v ro_pw="$HISAR_RO_PASSWORD" <<'EOSQL'
CREATE ROLE hisar_owner LOGIN PASSWORD :'owner_pw';
CREATE ROLE hisar_app   NOLOGIN NOBYPASSRLS;
CREATE ROLE hisar_ro    LOGIN NOBYPASSRLS PASSWORD :'ro_pw';

-- public şeması owner'ın; app ve ro yalnızca kullanır, nesne oluşturamaz
ALTER SCHEMA public OWNER TO hisar_owner;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO hisar_app, hisar_ro;

-- owner'ın göçle oluşturacağı tablolar için varsayılan yetkiler
ALTER DEFAULT PRIVILEGES FOR ROLE hisar_owner IN SCHEMA public
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO hisar_app;
ALTER DEFAULT PRIVILEGES FOR ROLE hisar_owner IN SCHEMA public
  GRANT USAGE, SELECT ON SEQUENCES TO hisar_app;
ALTER DEFAULT PRIVILEGES FOR ROLE hisar_owner IN SCHEMA public
  GRANT SELECT ON TABLES TO hisar_ro;
EOSQL

# Yalnızca test kapsayıcısı: hisar_app ile bağlanan testler (canlıda bu değişken yok → giriş kapalı kalır)
if [ -n "${HISAR_APP_PASSWORD:-}" ]; then
  psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" -v app_pw="$HISAR_APP_PASSWORD" <<'EOSQL'
ALTER ROLE hisar_app LOGIN PASSWORD :'app_pw';
EOSQL
fi
