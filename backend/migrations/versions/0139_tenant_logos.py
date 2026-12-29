"""platform: kurum logosu (IKK)

`tenant_logos`: yüklenen görselin yeniden kodlanmış WebP'si (en çok 64 KB); ham dosya ve dosya adı saklanmaz. Kurum
silinince CASCADE. RLS + FORCE; `hisar_ro` okuyamaz (yeni tablo ona kapalı doğar, göç 0136).

Revision ID: 0139
Revises: 0138
"""
from alembic import op

revision = "0139"
down_revision = "0138"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("""
    CREATE TABLE tenant_logos (
      tenant_id   uuid PRIMARY KEY REFERENCES tenants(id) ON DELETE CASCADE,
      image       bytea NOT NULL CHECK (length(image) BETWEEN 1 AND 65536),
      sha256      text NOT NULL CHECK (sha256 ~ '^[0-9a-f]{64}$'),
      updated_at  timestamptz NOT NULL DEFAULT now()
    )""")
    op.execute("ALTER TABLE tenant_logos ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE tenant_logos FORCE ROW LEVEL SECURITY")
    op.execute(f"""CREATE POLICY tenant_logos_tenant ON tenant_logos
                   USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")


def downgrade() -> None:
    op.execute("DROP TABLE tenant_logos")
