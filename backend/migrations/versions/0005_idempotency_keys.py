"""Idempotency kayıtları (docs/14 kalıp kataloğu, docs/02)

Revision ID: 0005
Revises: 0004
"""
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("""
    CREATE TABLE idempotency_keys (
      tenant_id     uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
      scope         text NOT NULL,
      key           text NOT NULL CHECK (length(key) BETWEEN 8 AND 200),
      request_hash  text NOT NULL,
      response      jsonb,
      created_at    timestamptz NOT NULL DEFAULT now(),
      PRIMARY KEY (tenant_id, scope, key)
    )
    """)
    op.execute("CREATE INDEX idempotency_keys_created ON idempotency_keys (created_at)")
    op.execute("ALTER TABLE idempotency_keys ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE idempotency_keys FORCE ROW LEVEL SECURITY")
    op.execute(f"""
    CREATE POLICY idempotency_keys_tenant ON idempotency_keys
      USING      (tenant_id = {_CURRENT_TENANT})
      WITH CHECK (tenant_id = {_CURRENT_TENANT})
    """)


def downgrade() -> None:
    op.execute("DROP TABLE idempotency_keys")
