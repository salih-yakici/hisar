"""Sandbox ağı: kurumun alan adı izin listesi (ADR-053)

Revision ID: 0046
Revises: 0045

tenant_sandbox_domains: sandbox'ın (kod çalıştırma) HTTPS ile çıkabileceği alan adları. Liste boşsa ağ kapalı;
  asistanda "internete çıkabilir" ayrıca açık olmalı. Joker yalnızca alt alan (`*.firma.com.tr`). Kurum başına
  tekil. RLS + FORCE, hisar_ro kapalı.
"""
from alembic import op

revision = "0046"
down_revision = "0045"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("""
    CREATE TABLE tenant_sandbox_domains (
      tenant_id   uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
      id          uuid NOT NULL DEFAULT gen_random_uuid(),
      domain      text NOT NULL CHECK (length(domain) BETWEEN 3 AND 255),
      note        text CHECK (length(note) <= 200),
      created_by  text,
      created_at  timestamptz NOT NULL DEFAULT now(),
      PRIMARY KEY (tenant_id, id),
      UNIQUE (tenant_id, domain)
    )""")
    op.execute("REVOKE ALL ON tenant_sandbox_domains FROM hisar_ro")
    op.execute("ALTER TABLE tenant_sandbox_domains ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE tenant_sandbox_domains FORCE ROW LEVEL SECURITY")
    op.execute(f"""CREATE POLICY tenant_sandbox_domains_tenant ON tenant_sandbox_domains
                   USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")


def downgrade() -> None:
    op.execute("DROP TABLE tenant_sandbox_domains")
