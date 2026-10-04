"""Koruma kuralları (1.10.6, ADR-019)

Revision ID: 0012
Revises: 0011

- Kiracı başına tek satır: ayarlar jsonb (KVKK paketi seçimleri + kurumun kuralları). Doğruluk kaynağı
  bu tablo; LiteLLM'deki koruyucu ve politika her kaydetmede buradan üretilir (yeniden uygulanabilir).
- `applied_at`: LiteLLM'e son başarılı uygulama. Kaydetme LiteLLM'e uygulanamazsa işlem geri alınır.
"""
from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("""
    CREATE TABLE tenant_guardrails (
      tenant_id    uuid PRIMARY KEY REFERENCES tenants(id) ON DELETE CASCADE,
      settings     jsonb NOT NULL,
      pack_version int NOT NULL,
      applied_at   timestamptz,
      updated_by   uuid,
      updated_at   timestamptz NOT NULL DEFAULT now()
    )""")
    op.execute("ALTER TABLE tenant_guardrails ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE tenant_guardrails FORCE ROW LEVEL SECURITY")
    op.execute(f"""
    CREATE POLICY tenant_guardrails_tenant ON tenant_guardrails
      USING      (tenant_id = {_CURRENT_TENANT})
      WITH CHECK (tenant_id = {_CURRENT_TENANT})""")


def downgrade() -> None:
    op.execute("DROP TABLE tenant_guardrails")
