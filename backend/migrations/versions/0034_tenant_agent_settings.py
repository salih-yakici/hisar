"""Kurum talimatı (docs/19 §3.1, ADR-041 eki)

Revision ID: 0034
Revises: 0033

tenant_agent_settings: kurumun BÜTÜN asistanlarına uygulanan talimat (dil, hitap, üslup). Katmanlı talimatta
platform kurallarından sonra, asistanın görevinden önce gelir. Genel asistanın kendi talimatı (0028) ayrı kalır.
"""
from alembic import op

revision = "0034"
down_revision = "0033"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("""
    CREATE TABLE tenant_agent_settings (
      tenant_id     uuid PRIMARY KEY REFERENCES tenants(id) ON DELETE CASCADE,
      instructions  text NOT NULL DEFAULT '' CHECK (length(instructions) <= 4000),
      changed_by    text,
      changed_at    timestamptz NOT NULL DEFAULT now()
    )""")
    op.execute("ALTER TABLE tenant_agent_settings ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE tenant_agent_settings FORCE ROW LEVEL SECURITY")
    op.execute(f"""CREATE POLICY tenant_agent_settings_tenant ON tenant_agent_settings
                   USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")


def downgrade() -> None:
    op.execute("DROP TABLE tenant_agent_settings")
