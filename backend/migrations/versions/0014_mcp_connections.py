"""MCP bağlantıları (1.10.8, ADR-021)

Revision ID: 0014
Revises: 0013

- mcp_connections: kiracının bağlantıları (RLS). Kimlik bilgisi YOK: LiteLLM'de (kendi şifrelemesiyle).
- mcp_review_queue: operatörün kiracılar arası onay kuyruğu — tenant_directory deseni (göç 0003):
  tetikleyiciyle beslenen RLS'siz izdüşüm, yalnızca kural dışı olmayan sütunlar; hisar_app okuyamaz,
  hisar_ops yalnızca okur. Onay/ret yazımı uygulama rolüyle, kiracı bağlamında (RLS) yapılır.
"""
from alembic import op

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("""
    CREATE TABLE mcp_connections (
      id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      tenant_id         uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
      slug              text NOT NULL CHECK (slug ~ '^[a-z0-9][a-z0-9-]{1,30}[a-z0-9]$'),
      name              text NOT NULL,
      catalog_slug      text,
      url               text NOT NULL,
      hosting           text NOT NULL CHECK (hosting IN ('kurum-ici', 'bulut')),
      status            text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'rejected')),
      review_note       text,
      server_id         text,
      server_name       text NOT NULL UNIQUE,
      enabled_tools     text[] NOT NULL DEFAULT '{}' CHECK (cardinality(enabled_tools) <= 20),
      created_by        uuid,
      created_at        timestamptz NOT NULL DEFAULT now(),
      updated_at        timestamptz NOT NULL DEFAULT now(),
      reviewed_at       timestamptz,
      CONSTRAINT mcp_connections_tenant_slug_key UNIQUE (tenant_id, slug)
    )""")
    op.execute("ALTER TABLE mcp_connections ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE mcp_connections FORCE ROW LEVEL SECURITY")
    op.execute(f"""
    CREATE POLICY mcp_connections_tenant ON mcp_connections
      USING      (tenant_id = {_CURRENT_TENANT})
      WITH CHECK (tenant_id = {_CURRENT_TENANT})""")

    op.execute("""
    CREATE TABLE mcp_review_queue (
      connection_id  uuid PRIMARY KEY,
      tenant_id      uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
      name           text NOT NULL,
      url            text NOT NULL,
      catalog_slug   text,
      hosting        text NOT NULL,
      status         text NOT NULL,
      created_at     timestamptz NOT NULL
    )""")
    op.execute("REVOKE ALL ON mcp_review_queue FROM hisar_app")
    op.execute("GRANT SELECT ON mcp_review_queue TO hisar_ops")
    op.execute("""
    CREATE FUNCTION mcp_review_queue_sync() RETURNS trigger
    LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
    BEGIN
      IF TG_OP = 'DELETE' THEN
        DELETE FROM mcp_review_queue WHERE connection_id = OLD.id;
        RETURN NULL;
      END IF;
      INSERT INTO mcp_review_queue (connection_id, tenant_id, name, url, catalog_slug, hosting, status, created_at)
      VALUES (NEW.id, NEW.tenant_id, NEW.name, NEW.url, NEW.catalog_slug, NEW.hosting, NEW.status, NEW.created_at)
      ON CONFLICT (connection_id) DO UPDATE SET name = EXCLUDED.name, status = EXCLUDED.status;
      RETURN NULL;
    END $$""")
    op.execute("""
    CREATE TRIGGER mcp_connections_review_sync AFTER INSERT OR UPDATE OR DELETE ON mcp_connections
    FOR EACH ROW EXECUTE FUNCTION mcp_review_queue_sync()""")


def downgrade() -> None:
    op.execute("DROP TABLE mcp_review_queue")
    op.execute("DROP TABLE mcp_connections")
    op.execute("DROP FUNCTION mcp_review_queue_sync()")
