"""Kurum skill deposu: taslak + değişmez yayın sürümleri (ADR-045)

Revision ID: 0037
Revises: 0036

tenant_skills: kurumun portalda yazdığı skill'in TASLAĞI (Agent Skills biçimi: ad, açıklama, tür, gövde, ek metin
  dosyaları). published_version = asistanların gördüğü sürüm; NULL = hiç yayınlanmadı (hiçbir asistanda çalışmaz).
tenant_skill_versions: yayınlanmış sürümler, DEĞİŞMEZ (assistant_versions kalıbı: UPDATE yasak, DELETE yalnızca
  skill / kurum silinince zincirleme). content_hash: içerik sha256'sı (taslak yayınla aynı mı).
İçerik kurumundur: RLS + FORCE, hisar_ro okuyamaz; denetim kaydına içerik yazılmaz.
"""
from alembic import op

revision = "0037"
down_revision = "0036"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"
_SLUG = r"^[a-z0-9]([a-z0-9-]{0,62}[a-z0-9])?$"


def _rls(table: str) -> None:
    op.execute(f"REVOKE ALL ON {table} FROM hisar_ro")
    op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
    op.execute(f"""CREATE POLICY {table}_tenant ON {table}
                   USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")


def upgrade() -> None:
    op.execute(f"""
    CREATE TABLE tenant_skills (
      tenant_id          uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
      slug               text NOT NULL CHECK (slug ~ '{_SLUG}'),
      title              text NOT NULL CHECK (length(title) BETWEEN 1 AND 80),
      description        text NOT NULL CHECK (length(description) BETWEEN 1 AND 1024),
      kind               text NOT NULL CHECK (kind IN ('bicim', 'gorev')),
      category           text NOT NULL DEFAULT '' CHECK (length(category) <= 40),
      body               text NOT NULL,
      files              jsonb NOT NULL DEFAULT '{{}}'::jsonb,
      published_version  int,
      created_by         text,
      created_at         timestamptz NOT NULL DEFAULT now(),
      changed_by         text,
      changed_at         timestamptz NOT NULL DEFAULT now(),
      PRIMARY KEY (tenant_id, slug)
    )""")
    _rls("tenant_skills")
    op.execute("""
    CREATE TABLE tenant_skill_versions (
      tenant_id     uuid NOT NULL,
      slug          text NOT NULL,
      version       int  NOT NULL CHECK (version >= 1),
      title         text NOT NULL,
      description   text NOT NULL,
      kind          text NOT NULL CHECK (kind IN ('bicim', 'gorev')),
      category      text NOT NULL DEFAULT '',
      body          text NOT NULL,
      files         jsonb NOT NULL DEFAULT '{}'::jsonb,
      content_hash  text NOT NULL CHECK (content_hash ~ '^[0-9a-f]{64}$'),
      note          text NOT NULL CHECK (length(note) BETWEEN 1 AND 500),
      warnings      int  NOT NULL DEFAULT 0,
      published_by  text,
      published_at  timestamptz NOT NULL DEFAULT now(),
      PRIMARY KEY (tenant_id, slug, version),
      FOREIGN KEY (tenant_id, slug) REFERENCES tenant_skills (tenant_id, slug) ON DELETE CASCADE
    )""")
    _rls("tenant_skill_versions")
    op.execute("""
    CREATE FUNCTION tenant_skill_versions_immutable() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
      IF TG_OP = 'UPDATE' OR pg_trigger_depth() = 1 THEN
        RAISE EXCEPTION 'tenant_skill_versions değiştirilemez';
      END IF;
      RETURN OLD;
    END $$""")
    op.execute("""CREATE TRIGGER tenant_skill_versions_immutable BEFORE UPDATE OR DELETE ON tenant_skill_versions
                  FOR EACH ROW EXECUTE FUNCTION tenant_skill_versions_immutable()""")


def downgrade() -> None:
    op.execute("DROP TABLE tenant_skill_versions")
    op.execute("DROP FUNCTION tenant_skill_versions_immutable()")
    op.execute("DROP TABLE tenant_skills")
