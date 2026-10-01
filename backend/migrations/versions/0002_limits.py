"""Kiracıya özel kısıt değerleri (docs/11-kisitlar.md)

Revision ID: 0002
Revises: 0001
"""
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("""
    CREATE TABLE limits (
      tenant_id   uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
      key         text NOT NULL,
      value       bigint NOT NULL CHECK (value >= 0),
      updated_by  text NOT NULL,
      updated_at  timestamptz NOT NULL DEFAULT now(),
      PRIMARY KEY (tenant_id, key)
    )
    """)
    op.execute("ALTER TABLE limits ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE limits FORCE ROW LEVEL SECURITY")
    op.execute(f"""
    CREATE POLICY limits_tenant ON limits
      USING      (tenant_id = {_CURRENT_TENANT})
      WITH CHECK (tenant_id = {_CURRENT_TENANT})
    """)


def downgrade() -> None:
    op.execute("DROP TABLE limits")
