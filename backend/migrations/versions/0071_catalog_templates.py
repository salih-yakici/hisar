"""Şablon kataloğu (SK, ADR-080): operatörün yayımladığı şablonlar, kiracısız

Revision ID: 0071
Revises: 0070

`catalog_templates` (taslak + durum + hedef), `catalog_template_versions` (yayımlanan sürüm, değişmez),
`catalog_template_audience` (hedef seçili kurumlarsa kurum listesi). Yazan yalnızca operatör rolü (`hisar_ops`,
ops-api), uygulama rolü okur, `hisar_ro` hiç görmez; hedef satırları kiracının (RLS + FORCE, pazaryeri kitle
tablosuyla aynı desen).
Dosya şablonları (`catalog/*.yaml`) yerleşik olarak kalır; kısa ad iki kaynakta tekil (uygulamada denetlenir).
"""
from alembic import op

revision = "0071"
down_revision = "0070"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"
_TABLES = ("catalog_templates", "catalog_template_versions", "catalog_template_audience")


def upgrade() -> None:
    op.execute("""
    CREATE TABLE catalog_templates (
      slug            text PRIMARY KEY CHECK (slug ~ '^[a-z0-9][a-z0-9-]{1,48}[a-z0-9]$'),
      status          text NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'published', 'withdrawn')),
      audience        text NOT NULL DEFAULT 'all' CHECK (audience IN ('all', 'selected')),
      draft           jsonb NOT NULL CHECK (jsonb_typeof(draft) = 'object'),
      latest_version  integer CHECK (latest_version >= 1),
      created_by      text NOT NULL CHECK (length(created_by) BETWEEN 1 AND 200),
      created_at      timestamptz NOT NULL DEFAULT now(),
      updated_at      timestamptz NOT NULL DEFAULT now(),
      published_at    timestamptz,
      CHECK ((status = 'draft') = (latest_version IS NULL))
    )""")
    op.execute("""
    CREATE TABLE catalog_template_versions (
      slug          text NOT NULL REFERENCES catalog_templates(slug) ON DELETE CASCADE,
      version       integer NOT NULL CHECK (version >= 1),
      document      jsonb NOT NULL CHECK (jsonb_typeof(document) = 'object'),
      published_by  text NOT NULL CHECK (length(published_by) BETWEEN 1 AND 200),
      published_at  timestamptz NOT NULL DEFAULT now(),
      PRIMARY KEY (slug, version)
    )""")
    op.execute("""
    CREATE TABLE catalog_template_audience (
      slug       text NOT NULL REFERENCES catalog_templates(slug) ON DELETE CASCADE,
      tenant_id  uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
      PRIMARY KEY (slug, tenant_id)
    )""")
    for table in _TABLES:
        op.execute(f"REVOKE ALL ON {table} FROM hisar_app, hisar_ro")
        op.execute(f"GRANT SELECT ON {table} TO hisar_app")          # hata ayıklama rolü (hisar_ro) bu kataloğu görmez
    op.execute("GRANT INSERT, UPDATE ON catalog_templates TO hisar_ops")
    op.execute("GRANT SELECT ON catalog_templates, catalog_template_versions, catalog_template_audience TO hisar_ops")
    op.execute("GRANT INSERT ON catalog_template_versions TO hisar_ops")              # sürüm değişmez: UPDATE yok
    op.execute("GRANT INSERT, DELETE ON catalog_template_audience TO hisar_ops")
    op.execute("ALTER TABLE catalog_template_audience ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE catalog_template_audience FORCE ROW LEVEL SECURITY")
    op.execute(f"""CREATE POLICY catalog_template_audience_tenant ON catalog_template_audience
                   USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")
    op.execute("""CREATE POLICY catalog_template_audience_ops ON catalog_template_audience TO hisar_ops
                  USING (true) WITH CHECK (true)""")


def downgrade() -> None:
    for table in reversed(_TABLES):
        op.execute(f"DROP TABLE {table}")
