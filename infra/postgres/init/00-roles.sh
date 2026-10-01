#!/bin/bash
# ADR-010: üç rol. Uygulama tablo sahibi DEĞİL, RLS'i atlayamaz.
# Yalnızca boş volume'da (ilk init) çalışır. Parola değişikliği → ALTER ROLE elle
# veya `make clean` sonrası yeniden init.
set -euo pipefail

: "${LLMPLAT_OWNER_PASSWORD:?}" "${LLMPLAT_APP_PASSWORD:?}" "${LLMPLAT_RO_PASSWORD:?}"

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
  -v owner_pw="$LLMPLAT_OWNER_PASSWORD" \
  -v app_pw="$LLMPLAT_APP_PASSWORD" \
  -v ro_pw="$LLMPLAT_RO_PASSWORD" <<'EOSQL'
CREATE ROLE llmplat_owner LOGIN PASSWORD :'owner_pw';
CREATE ROLE llmplat_app   LOGIN NOBYPASSRLS PASSWORD :'app_pw';
CREATE ROLE llmplat_ro    LOGIN NOBYPASSRLS PASSWORD :'ro_pw';

-- public şeması owner'ın; app ve ro yalnızca kullanır, nesne oluşturamaz
ALTER SCHEMA public OWNER TO llmplat_owner;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO llmplat_app, llmplat_ro;

-- owner'ın göçle oluşturacağı tablolar için varsayılan yetkiler
ALTER DEFAULT PRIVILEGES FOR ROLE llmplat_owner IN SCHEMA public
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO llmplat_app;
ALTER DEFAULT PRIVILEGES FOR ROLE llmplat_owner IN SCHEMA public
  GRANT USAGE, SELECT ON SEQUENCES TO llmplat_app;
ALTER DEFAULT PRIVILEGES FOR ROLE llmplat_owner IN SCHEMA public
  GRANT SELECT ON TABLES TO llmplat_ro;
EOSQL
