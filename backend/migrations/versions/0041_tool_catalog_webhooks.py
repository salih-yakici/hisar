"""Araç kataloğu, webhook (ADR-048)

Revision ID: 0041
Revises: 0040

mcp_tools: bağlantının araçları (ad, açıklama, girdi şeması, ipuçları, gömme) — agent-service canlı listelemek
  yerine buradan okur; anlamsal seçim gömme üzerinden. RLS + FORCE, hisar_ro kapalı (kurumun sistem tanımı).
mcp_connections.enabled_tools / write_tools: bağlantı başına 20 → 200 araç (çok araçlı sistemler; modele giden
  sayıyı seçim katmanı sınırlar).
tenant_webhooks: kurumun webhook adresleri (imza sırrı şifreli değil, özetiyle karşılaştırılmaz: imza için ham
  sır gerekir — yalnızca uygulama rolü okur, hisar_ro kapalı).
webhook_deliveries: gönderim kaydı (içeriksiz özet, deneme sayısı, son hata). Saklama webhook_retention_days.
"""
from alembic import op

revision = "0041"
down_revision = "0040"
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
    op.execute("""
    CREATE TABLE mcp_tools (
      tenant_id      uuid NOT NULL,
      connection_id  uuid NOT NULL,
      name           text NOT NULL CHECK (length(name) BETWEEN 1 AND 200),
      title          text,
      description    text NOT NULL DEFAULT '',
      input_schema   jsonb NOT NULL,
      read_only      boolean NOT NULL DEFAULT false,
      destructive    boolean NOT NULL DEFAULT false,
      schema_tokens  int NOT NULL DEFAULT 0,
      schema_hash    text NOT NULL,
      embedding      vector(1024),
      listed_at      timestamptz NOT NULL DEFAULT now(),
      PRIMARY KEY (tenant_id, connection_id, name),
      FOREIGN KEY (connection_id) REFERENCES mcp_connections (id) ON DELETE CASCADE
    )""")
    op.execute("CREATE INDEX mcp_tools_unembedded ON mcp_tools (tenant_id) WHERE embedding IS NULL")
    _rls("mcp_tools")
    for column in ("enabled_tools", "write_tools"):
        op.execute(f"ALTER TABLE mcp_connections DROP CONSTRAINT mcp_connections_{column}_check")
        op.execute(f"ALTER TABLE mcp_connections ADD CONSTRAINT mcp_connections_{column}_check "
                   f"CHECK (cardinality({column}) <= 200)")
    op.execute("""
    CREATE TABLE tenant_webhooks (
      tenant_id     uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
      id            uuid NOT NULL DEFAULT gen_random_uuid(),
      url           text NOT NULL CHECK (url ~ '^https?://' AND length(url) <= 500),   -- http yalnızca geliştirme
      events        text[] NOT NULL CHECK (events <@ ARRAY['run.requires_action', 'run.completed', 'run.failed']
                                           AND cardinality(events) >= 1),
      secret        text NOT NULL,
      status        text NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'suspended')),
      failures      int NOT NULL DEFAULT 0,
      last_status   text,
      last_error    text,
      last_at       timestamptz,
      created_by    text,
      created_at    timestamptz NOT NULL DEFAULT now(),
      PRIMARY KEY (tenant_id, id)
    )""")
    _rls("tenant_webhooks")
    op.execute("""
    CREATE TABLE webhook_deliveries (
      tenant_id     uuid NOT NULL,
      id            uuid NOT NULL DEFAULT gen_random_uuid(),
      webhook_id    uuid NOT NULL,
      event         text NOT NULL,
      payload       jsonb NOT NULL,
      status        text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'delivered', 'failed')),
      attempts      int NOT NULL DEFAULT 0,
      last_error    text,
      created_at    timestamptz NOT NULL DEFAULT now(),
      delivered_at  timestamptz,
      PRIMARY KEY (tenant_id, id),
      FOREIGN KEY (tenant_id, webhook_id) REFERENCES tenant_webhooks (tenant_id, id) ON DELETE CASCADE
    )""")
    op.execute("CREATE INDEX webhook_deliveries_created ON webhook_deliveries (created_at)")
    _rls("webhook_deliveries")


def downgrade() -> None:
    op.execute("DROP TABLE webhook_deliveries")
    op.execute("DROP TABLE tenant_webhooks")
    for column in ("enabled_tools", "write_tools"):
        op.execute(f"ALTER TABLE mcp_connections DROP CONSTRAINT mcp_connections_{column}_check")
        op.execute(f"ALTER TABLE mcp_connections ADD CONSTRAINT mcp_connections_{column}_check "
                   f"CHECK (cardinality({column}) <= 20)")
    op.execute("DROP TABLE mcp_tools")
