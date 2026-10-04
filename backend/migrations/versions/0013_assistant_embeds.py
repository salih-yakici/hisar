"""Asistan gömme ayarları (1.10.7, ADR-020)

Revision ID: 0013
Revises: 0012

- Asistan başına izin (etkin/pasif) ve izinli kaynaklar (iframe'i kim çerçeveleyebilir: CSP frame-ancestors).
- Bileşik FK: başka kiracının asistanına ayar yazılamaz; asistan silinince ayar da düşer.
- Oturumlar tabloda değil: 15 dakikalık belirteç Redis'te (embedsess:*), yalnızca özeti tutulur.
"""
from alembic import op

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("""
    CREATE TABLE assistant_embeds (
      tenant_id        uuid NOT NULL,
      assistant_id     uuid NOT NULL,
      enabled          boolean NOT NULL DEFAULT false,
      allowed_origins  text[] NOT NULL DEFAULT '{}' CHECK (cardinality(allowed_origins) <= 10),
      updated_at       timestamptz NOT NULL DEFAULT now(),
      PRIMARY KEY (tenant_id, assistant_id),
      CONSTRAINT assistant_embeds_assistant_fkey FOREIGN KEY (tenant_id, assistant_id)
        REFERENCES assistants (tenant_id, id) ON DELETE CASCADE
    )""")
    op.execute("ALTER TABLE assistant_embeds ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE assistant_embeds FORCE ROW LEVEL SECURITY")
    op.execute(f"""
    CREATE POLICY assistant_embeds_tenant ON assistant_embeds
      USING      (tenant_id = {_CURRENT_TENANT})
      WITH CHECK (tenant_id = {_CURRENT_TENANT})""")


def downgrade() -> None:
    op.execute("DROP TABLE assistant_embeds")
