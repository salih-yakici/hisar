"""Bağlantı kimlik kipi (ADR-072, KK2): kurum hesabı | her kullanıcı kendi hesabı | karma

Revision ID: 0062
Revises: 0061

mcp_connections.identity_mode: tenant (bugünkü: kurumun tek kimliği) | user (kullanıcı başına OAuth; belirteci geçit
  saklar, kullanıcının anahtarındaki `user_id`'ye bağlı) | mixed (okuma kurum kimliğiyle, yazma kullanıcının
  kimliğiyle). Karma kipte ikinci LiteLLM sunucusu `user_server_id` / `user_server_name` (yazma araçları onun
  üzerinden çağrılır). `catalog_subject`: araç listesini kendi bağlantısıyla okuyan yöneticinin kimliği (kullanıcı
  kipinde kurumsal kimlik yok).
mcp_oauth_clients: bağlantının OAuth istemcisi — yetki sunucusu uçları (keşiften ya da yöneticiden), istemci kimliği,
  sır (AES-GCM, API_SECRETS_KEY; bağlam bağlantı kimliği), kapsamlar, kayıt yolu (dcr | manual). Kullanıcı
  belirteci burada YOK: LiteLLM'de. RLS + FORCE, hisar_ro kapalı.
"""
from alembic import op

revision = "0062"
down_revision = "0061"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("""
    ALTER TABLE mcp_connections
      ADD COLUMN identity_mode text NOT NULL DEFAULT 'tenant' CHECK (identity_mode IN ('tenant', 'user', 'mixed')),
      ADD COLUMN user_server_id text,
      ADD COLUMN user_server_name text UNIQUE,
      ADD COLUMN catalog_subject text CHECK (length(catalog_subject) <= 200),
      ADD CONSTRAINT mcp_connections_mixed_server CHECK ((identity_mode = 'mixed') = (user_server_name IS NOT NULL))
    """)
    op.execute("""
    CREATE TABLE mcp_oauth_clients (
      tenant_id               uuid NOT NULL,
      connection_id           uuid NOT NULL REFERENCES mcp_connections (id) ON DELETE CASCADE,
      issuer                  text CHECK (length(issuer) <= 500),
      authorization_endpoint  text NOT NULL CHECK (length(authorization_endpoint) <= 500),
      token_endpoint          text NOT NULL CHECK (length(token_endpoint) <= 500),
      registration            text NOT NULL CHECK (registration IN ('dcr', 'manual')),
      client_id               text NOT NULL CHECK (length(client_id) BETWEEN 1 AND 300),
      client_secret_enc       text,
      scopes                  text[] NOT NULL DEFAULT '{}' CHECK (cardinality(scopes) <= 30),
      created_at              timestamptz NOT NULL DEFAULT now(),
      updated_at              timestamptz NOT NULL DEFAULT now(),
      PRIMARY KEY (tenant_id, connection_id)
    )""")
    op.execute("REVOKE ALL ON mcp_oauth_clients FROM hisar_ro")
    op.execute("ALTER TABLE mcp_oauth_clients ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE mcp_oauth_clients FORCE ROW LEVEL SECURITY")
    op.execute(f"""CREATE POLICY mcp_oauth_clients_tenant ON mcp_oauth_clients
                   USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")


def downgrade() -> None:
    op.execute("DROP TABLE mcp_oauth_clients")
    op.execute("""
    ALTER TABLE mcp_connections DROP CONSTRAINT mcp_connections_mixed_server,
      DROP COLUMN catalog_subject, DROP COLUMN user_server_name, DROP COLUMN user_server_id,
      DROP COLUMN identity_mode
    """)
