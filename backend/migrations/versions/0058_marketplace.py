"""Ajan pazaryeri altyapısı (MP adım 1, ADR-062): kurumlar arası katalog + kurumun kurulumları

Revision ID: 0058
Revises: 0057

Pazaryeri bu aşamada kapalı altyapıdır (`marketplace_enabled` = 0). İki tür tablo:
- **Katalog** (ürün kataloğu, kiracı verisi değil; `model_prices` deseni): `publishers`, `agent_packages`,
  `package_versions`, `package_audience` (kitle satırı kiracı başına, RLS + FORCE). Yazan yalnızca `hisar_ops`
  (operatörün yayımı, `make package-publish`);
  `hisar_app` yalnızca okur. Mühürlü içerik (`sealed_content`) platformun açık anahtarıyla şifrelidir, yalnızca
  harness çözer (MP MK2); `hisar_ro` o sütunu da göremez (sütun yetkisi).
- **Kurumun tablosu** `installations` (RLS + FORCE): kurulan paket sürümü, kurumdaki kısa ad (`agent:<kısa ad>`,
  MP MK5) ve yapılandırma değerleri. Paket silinmez (yalnızca görünürlüğü daralır), bu yüzden kurulumun sürüm bağı
  silinemez FK'dir.
"""
from alembic import op

revision = "0058"
down_revision = "0057"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"
_SLUG = "~ '^[a-z0-9][a-z0-9-]{1,62}$'"
_CATALOG = ("publishers", "agent_packages", "package_versions", "package_audience")


def upgrade() -> None:
    op.execute(f"""
    CREATE TABLE publishers (
      id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      slug        text NOT NULL UNIQUE CHECK (slug {_SLUG}),
      name        text NOT NULL CHECK (length(name) BETWEEN 1 AND 120),
      kind        text NOT NULL CHECK (kind IN ('hisar', 'partner')),
      created_at  timestamptz NOT NULL DEFAULT now()
    )""")
    op.execute(f"""
    CREATE TABLE agent_packages (
      id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      publisher_id  uuid NOT NULL REFERENCES publishers(id),
      slug          text NOT NULL UNIQUE CHECK (slug {_SLUG}),
      visibility    text NOT NULL DEFAULT 'internal' CHECK (visibility IN ('public', 'private', 'internal')),
      kind          text NOT NULL CHECK (kind IN ('open', 'sealed')),
      hide_tools    boolean NOT NULL DEFAULT false,      -- koşu izinde araç adları da gizli (MP MK4)
      created_at    timestamptz NOT NULL DEFAULT now(),
      updated_at    timestamptz NOT NULL DEFAULT now()
    )""")
    op.execute("""
    CREATE TABLE package_versions (
      package_id      uuid NOT NULL REFERENCES agent_packages(id),
      version         integer NOT NULL CHECK (version >= 1),
      name            text NOT NULL CHECK (length(name) BETWEEN 1 AND 120),
      description     text NOT NULL CHECK (length(description) BETWEEN 1 AND 2000),
      category        text CHECK (length(category) <= 60),
      release_note    text CHECK (length(release_note) <= 2000),
      config_schema   jsonb NOT NULL DEFAULT '{"fields": []}',
      sealed_content  text NOT NULL,                    -- mühürlü tanım (X25519 + AES-GCM; bağlam paket + sürüm)
      content_digest  text NOT NULL CHECK (content_digest ~ '^[0-9a-f]{64}$'),
      published_by    text NOT NULL,
      published_at    timestamptz NOT NULL DEFAULT now(),
      PRIMARY KEY (package_id, version),
      UNIQUE (package_id, content_digest)                -- aynı içerik ikinci kez yayımlanmaz
    )""")
    op.execute("""
    CREATE TABLE package_audience (
      package_id  uuid NOT NULL REFERENCES agent_packages(id) ON DELETE CASCADE,
      tenant_id   uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
      PRIMARY KEY (package_id, tenant_id)
    )""")
    for table in _CATALOG:
        op.execute(f"REVOKE ALL ON {table} FROM hisar_app, hisar_ro")
        op.execute(f"GRANT SELECT ON {table} TO hisar_app")
        op.execute(f"GRANT SELECT, INSERT, UPDATE ON {table} TO hisar_ops")
    op.execute("GRANT DELETE ON package_audience TO hisar_ops")
    # Kitle satırı kiracınındır: kurum yalnızca kendi satırını görür; operatör aracı kurumun bağlamında yazar
    op.execute("ALTER TABLE package_audience ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE package_audience FORCE ROW LEVEL SECURITY")
    op.execute(f"""CREATE POLICY package_audience_tenant ON package_audience
                   USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")
    # Operatör paketin bütün kitlesini yönetir (kitleyi değiştir / daralt); uygulama rolü yalnızca kendi satırını
    op.execute("CREATE POLICY package_audience_ops ON package_audience TO hisar_ops USING (true) WITH CHECK (true)")
    op.execute("GRANT SELECT ON publishers, agent_packages, package_audience TO hisar_ro")
    op.execute("GRANT SELECT (package_id, version, name, description, category, release_note, config_schema, "
               "content_digest, published_by, published_at) ON package_versions TO hisar_ro")

    op.execute(f"""
    CREATE TABLE installations (
      tenant_id       uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
      id              uuid NOT NULL DEFAULT gen_random_uuid(),
      slug            text NOT NULL CHECK (slug {_SLUG}),
      package_id      uuid NOT NULL,
      version         integer NOT NULL,
      config          jsonb NOT NULL DEFAULT '{{}}' CHECK (jsonb_typeof(config) = 'object'),
      status          text NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'needs_config')),
      installed_by    text NOT NULL,
      created_at      timestamptz NOT NULL DEFAULT now(),
      updated_at      timestamptz NOT NULL DEFAULT now(),
      PRIMARY KEY (tenant_id, id),
      UNIQUE (tenant_id, slug),
      FOREIGN KEY (package_id, version) REFERENCES package_versions(package_id, version)
    )""")
    op.execute("ALTER TABLE installations ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE installations FORCE ROW LEVEL SECURITY")
    op.execute(f"""CREATE POLICY installations_tenant ON installations
                   USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")
    op.execute("REVOKE ALL ON installations FROM hisar_ro")
    op.execute("GRANT SELECT (tenant_id, id, slug, package_id, version, status, installed_by, created_at, updated_at) "
               "ON installations TO hisar_ro")


def downgrade() -> None:
    op.execute("DROP TABLE installations")
    for table in reversed(_CATALOG):
        op.execute(f"DROP TABLE {table}")
