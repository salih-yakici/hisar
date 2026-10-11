"""Bağlı sistem araçları için kurum kuralları (ADR-049)

Revision ID: 0042
Revises: 0041

tool_rules: bağlantının bir aracı (ya da "*" bütün araçları) için koşullar + sonuç (allow | approve | deny), sıra,
asistan / kanal kapsamı. Bağlantı silinince kuralları da gider. RLS + FORCE, hisar_ro kapalı (kurumun politikası).
"""
from alembic import op

revision = "0042"
down_revision = "0041"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("""
    CREATE TABLE tool_rules (
      tenant_id      uuid NOT NULL,
      id             uuid NOT NULL DEFAULT gen_random_uuid(),
      name           text NOT NULL CHECK (length(name) BETWEEN 1 AND 80),
      enabled        boolean NOT NULL DEFAULT true,
      connection_id  uuid NOT NULL REFERENCES mcp_connections (id) ON DELETE CASCADE,
      tool           text NOT NULL CHECK (length(tool) BETWEEN 1 AND 200),
      conditions     jsonb NOT NULL DEFAULT '[]'::jsonb,
      effect         text NOT NULL CHECK (effect IN ('allow', 'approve', 'deny')),
      message        text NOT NULL DEFAULT '' CHECK (length(message) <= 300),
      assistants     text[] NOT NULL DEFAULT '{}',
      channels       text[] NOT NULL DEFAULT '{}'
                     CHECK (channels <@ ARRAY['portal', 'api', 'embed', 'preview', 'eval']),
      position       int NOT NULL DEFAULT 0,
      created_by     text,
      updated_at     timestamptz NOT NULL DEFAULT now(),
      PRIMARY KEY (tenant_id, id)
    )""")
    op.execute("CREATE INDEX tool_rules_order ON tool_rules (tenant_id, position)")
    op.execute("REVOKE ALL ON tool_rules FROM hisar_ro")
    op.execute("ALTER TABLE tool_rules ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE tool_rules FORCE ROW LEVEL SECURITY")
    op.execute(f"""CREATE POLICY tool_rules_tenant ON tool_rules
                   USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")


def downgrade() -> None:
    op.execute("DROP TABLE tool_rules")
