"""API bağlantısı (ADR-051): müşterinin REST API'si, iç köprü (api-bridge) üzerinden MCP sunucusu gibi

Revision ID: 0044
Revises: 0043

mcp_connections.kind: mcp (müşterinin MCP sunucusu) | api (REST API, köprü). API bağlantısı da bir mcp_connections
  satırıdır: katalog, araç seçimi, kurum kuralları, onaylı yazma, bağımlılık uyarıları ve operatör onayı aynen işler.
  `url` kurumun temel adresidir (operatör onay kuyruğunda görünür); LiteLLM'deki sunucu köprünün iç adresini kullanır.
api_connections: bağlantıya 1-1 — kimlik türü (yok / bearer / başlıkta ya da sorguda API anahtarı / basic),
  anahtarın adı, şifreli sır (AES-GCM, API_SECRETS_KEY; bağlam bağlantı kimliği — yalnızca köprü çözer), kaynak
  (openapi / manual), spec başlığı, sürümü, özeti.
api_operations: işlemler — araç adı, yöntem, yol, açıklama, parametreler, gövde şeması, sınıf (read / write /
  destructive; yöntemden, yalnızca daraltılır), girdi şeması. RLS + FORCE, hisar_ro kapalı.
"""
from alembic import op

revision = "0044"
down_revision = "0043"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"


def _rls(table: str) -> None:
    op.execute(f"REVOKE ALL ON {table} FROM hisar_ro")
    op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
    op.execute(f"""CREATE POLICY {table}_tenant ON {table}
                   USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")


def upgrade() -> None:
    op.execute("ALTER TABLE mcp_connections ADD COLUMN kind text NOT NULL DEFAULT 'mcp' "
               "CHECK (kind IN ('mcp', 'api'))")
    op.execute("""
    CREATE TABLE api_connections (
      tenant_id      uuid NOT NULL,
      connection_id  uuid NOT NULL REFERENCES mcp_connections (id) ON DELETE CASCADE,
      auth           text NOT NULL CHECK (auth IN ('none', 'bearer', 'api_key_header', 'api_key_query', 'basic')),
      auth_name      text CHECK (auth_name ~ '^[A-Za-z0-9_-]{1,64}$'),
      secret_enc     text,
      source         text NOT NULL CHECK (source IN ('openapi', 'manual')),
      spec_title     text CHECK (length(spec_title) <= 120),
      spec_version   text CHECK (length(spec_version) <= 40),
      created_at     timestamptz NOT NULL DEFAULT now(),
      updated_at     timestamptz NOT NULL DEFAULT now(),
      PRIMARY KEY (tenant_id, connection_id),
      CHECK ((auth = 'none') = (secret_enc IS NULL)),
      CHECK ((auth IN ('api_key_header', 'api_key_query')) = (auth_name IS NOT NULL))
    )""")
    _rls("api_connections")
    op.execute("""
    CREATE TABLE api_operations (
      tenant_id      uuid NOT NULL,
      connection_id  uuid NOT NULL,
      name           text NOT NULL CHECK (name ~ '^[A-Za-z0-9_]{1,64}$'),
      method         text NOT NULL CHECK (method IN ('get', 'head', 'post', 'put', 'patch', 'delete')),
      path           text NOT NULL CHECK (path ~ '^/' AND length(path) <= 300),
      description    text NOT NULL CHECK (length(description) BETWEEN 1 AND 1000),
      params         jsonb NOT NULL DEFAULT '[]',
      body           jsonb,
      body_required  boolean NOT NULL DEFAULT false,
      kind           text NOT NULL CHECK (kind IN ('read', 'write', 'destructive')),
      position       integer NOT NULL DEFAULT 0,
      PRIMARY KEY (tenant_id, connection_id, name),
      FOREIGN KEY (tenant_id, connection_id) REFERENCES api_connections (tenant_id, connection_id) ON DELETE CASCADE
    )""")
    _rls("api_operations")


def downgrade() -> None:
    op.execute("DROP TABLE api_operations")
    op.execute("DROP TABLE api_connections")
    op.execute("ALTER TABLE mcp_connections DROP COLUMN kind")
