"""Sandbox ağı: kurumun seçtiği internet kipi ve engel listesi (IE adım 4, ADR-081)

Revision ID: 0074
Revises: 0073

tenant_sandbox_internet: kurumun kipi — `allowlist` (varsayılan; satır yoksa da bu) ya da `open` (HTTPS ile bütün
  genel internet, engel listesi dışında). Kiracı başına tek satır. RLS + FORCE, hisar_ro kapalı.
tenant_sandbox_domains.kind: `allow` (izin listesi, bugünkü satırlar) ya da `block` (açık kipte engel listesi).
  Kip değişince öteki türün satırları kalır, yalnızca etkisiz olur. Tekillik tür içinde.
"""
from alembic import op

revision = "0074"
down_revision = "0073"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("""
    CREATE TABLE tenant_sandbox_internet (
      tenant_id   uuid PRIMARY KEY REFERENCES tenants(id) ON DELETE CASCADE,
      mode        text NOT NULL CHECK (mode IN ('allowlist', 'open')),
      updated_by  text,
      updated_at  timestamptz NOT NULL DEFAULT now()
    )""")
    op.execute("REVOKE ALL ON tenant_sandbox_internet FROM hisar_ro")
    op.execute("ALTER TABLE tenant_sandbox_internet ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE tenant_sandbox_internet FORCE ROW LEVEL SECURITY")
    op.execute(f"""CREATE POLICY tenant_sandbox_internet_tenant ON tenant_sandbox_internet
                   USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")
    op.execute("ALTER TABLE tenant_sandbox_domains ADD COLUMN kind text NOT NULL DEFAULT 'allow' "
               "CHECK (kind IN ('allow', 'block'))")
    op.execute("ALTER TABLE tenant_sandbox_domains DROP CONSTRAINT tenant_sandbox_domains_tenant_id_domain_key")
    op.execute("ALTER TABLE tenant_sandbox_domains ADD CONSTRAINT tenant_sandbox_domains_tenant_kind_domain_key "
               "UNIQUE (tenant_id, kind, domain)")


def downgrade() -> None:
    op.execute("DELETE FROM tenant_sandbox_domains WHERE kind = 'block'")
    op.execute("ALTER TABLE tenant_sandbox_domains DROP CONSTRAINT tenant_sandbox_domains_tenant_kind_domain_key")
    op.execute("ALTER TABLE tenant_sandbox_domains ADD CONSTRAINT tenant_sandbox_domains_tenant_id_domain_key "
               "UNIQUE (tenant_id, domain)")
    op.execute("ALTER TABLE tenant_sandbox_domains DROP COLUMN kind")
    op.execute("DROP TABLE tenant_sandbox_internet")
