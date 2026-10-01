"""Kiracı yaşam döngüsü + kiracılar arası dizin (ADR-014)

Revision ID: 0003
Revises: 0002

tenant_directory, tenants'ın tetikleyiciyle beslenen izdüşümüdür. RLS'siz ama
hisar_app doğrudan okuyamaz; yalnızca aşağıdaki SECURITY DEFINER fonksiyonlarla
tek değer sorar. Fonksiyonların sahibi hisar_owner'dır ve directory'nin sahibi de
odur — tenants'a dokunmazlar (FORCE yüzünden sahip de tenants'ta RLS'e tabidir).
"""
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

_STATUSES = "('pending_approval', 'provisioning', 'active', 'suspended', 'rejected')"


def upgrade() -> None:
    op.execute("ALTER TABLE tenants ALTER COLUMN status SET DEFAULT 'pending_approval'")
    op.execute(f"ALTER TABLE tenants ADD CONSTRAINT tenants_status_check CHECK (status IN {_STATUSES})")
    op.execute("ALTER TABLE tenants ADD COLUMN litellm_team_id text UNIQUE")
    op.execute("ALTER TABLE tenants ADD COLUMN requested_by text")
    op.execute("ALTER TABLE users ADD COLUMN last_login_at timestamptz")

    op.execute("""
    CREATE TABLE tenant_directory (
      tenant_id     uuid PRIMARY KEY REFERENCES tenants(id) ON DELETE CASCADE,
      slug          text UNIQUE NOT NULL,
      status        text NOT NULL,
      idp_org_id    text UNIQUE,
      requested_by  text,
      created_at    timestamptz NOT NULL
    )
    """)
    op.execute("CREATE INDEX tenant_directory_requested_by ON tenant_directory (requested_by)")
    op.execute("REVOKE ALL ON tenant_directory FROM hisar_app")

    op.execute("""
    CREATE FUNCTION tenant_directory_sync() RETURNS trigger
    LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
    BEGIN
      INSERT INTO tenant_directory (tenant_id, slug, status, idp_org_id, requested_by, created_at)
      VALUES (NEW.id, NEW.slug, NEW.status, NEW.idp_org_id, NEW.requested_by, NEW.created_at)
      ON CONFLICT (tenant_id) DO UPDATE
        SET slug = EXCLUDED.slug, status = EXCLUDED.status,
            idp_org_id = EXCLUDED.idp_org_id, requested_by = EXCLUDED.requested_by;
      RETURN NULL;
    END $$
    """)
    op.execute("""
    CREATE TRIGGER tenants_directory_sync AFTER INSERT OR UPDATE ON tenants
    FOR EACH ROW EXECUTE FUNCTION tenant_directory_sync()
    """)

    op.execute("""
    CREATE FUNCTION tenant_for_org_alias(p_alias text)
    RETURNS TABLE (tenant_id uuid, status text)
    LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_temp AS $$
      SELECT d.tenant_id, d.status FROM tenant_directory d WHERE d.slug = p_alias
    $$
    """)
    op.execute("""
    CREATE FUNCTION signup_for_subject(p_sub text)
    RETURNS TABLE (tenant_id uuid, slug text, status text)
    LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_temp AS $$
      SELECT d.tenant_id, d.slug, d.status FROM tenant_directory d
      WHERE d.requested_by = p_sub
      ORDER BY d.created_at DESC LIMIT 1
    $$
    """)
    op.execute("""
    CREATE FUNCTION active_tenant_count() RETURNS int
    LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_temp AS $$
      -- kapasiteyi tutan: etkin + kurulumu süren (yarıda kalan da yer tutar)
      SELECT count(*)::int FROM tenant_directory WHERE status IN ('active', 'provisioning')
    $$
    """)
    for fn in ("tenant_for_org_alias(text)", "signup_for_subject(text)", "active_tenant_count()"):
        op.execute(f"REVOKE ALL ON FUNCTION {fn} FROM PUBLIC")
        op.execute(f"GRANT EXECUTE ON FUNCTION {fn} TO hisar_app")
    op.execute("REVOKE ALL ON FUNCTION tenant_directory_sync() FROM PUBLIC")


def downgrade() -> None:
    op.execute("DROP FUNCTION active_tenant_count()")
    op.execute("DROP FUNCTION signup_for_subject(text)")
    op.execute("DROP FUNCTION tenant_for_org_alias(text)")
    op.execute("DROP TRIGGER tenants_directory_sync ON tenants")
    op.execute("DROP FUNCTION tenant_directory_sync()")
    op.execute("DROP TABLE tenant_directory")
    op.execute("ALTER TABLE users DROP COLUMN last_login_at")
    op.execute("ALTER TABLE tenants DROP COLUMN requested_by")
    op.execute("ALTER TABLE tenants DROP COLUMN litellm_team_id")
    op.execute("ALTER TABLE tenants DROP CONSTRAINT tenants_status_check")
    op.execute("ALTER TABLE tenants ALTER COLUMN status SET DEFAULT 'active'")
