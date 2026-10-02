"""Kayıt sertleştirme (security Z10)

Revision ID: 0006
Revises: 0005

- tenants.requester_email: operatörün onayda alan adını görmesi için
- tenant_directory.name / requester_email_domain: kör onayı kaldırır (hisar_ro okur)
- kullanıcı başına tek açık başvuru: kısmi benzersiz indeks (eşzamanlı istek yarışı)
"""
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE tenants ADD COLUMN requester_email text")
    op.execute("ALTER TABLE tenant_directory ADD COLUMN name text")
    op.execute("ALTER TABLE tenant_directory ADD COLUMN requester_email_domain text")
    op.execute("""
    CREATE UNIQUE INDEX tenants_one_open_application ON tenants (requested_by)
      WHERE status IN ('pending_approval', 'provisioning')
    """)
    op.execute("""
    CREATE OR REPLACE FUNCTION tenant_directory_sync() RETURNS trigger
    LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
    BEGIN
      INSERT INTO tenant_directory (tenant_id, slug, status, idp_org_id, requested_by, created_at,
                                    name, requester_email_domain)
      VALUES (NEW.id, NEW.slug, NEW.status, NEW.idp_org_id, NEW.requested_by, NEW.created_at,
              NEW.name, lower(split_part(NEW.requester_email, '@', 2)))
      ON CONFLICT (tenant_id) DO UPDATE
        SET slug = EXCLUDED.slug, status = EXCLUDED.status, idp_org_id = EXCLUDED.idp_org_id,
            requested_by = EXCLUDED.requested_by, name = EXCLUDED.name,
            requester_email_domain = EXCLUDED.requester_email_domain;
      RETURN NULL;
    END $$
    """)


def downgrade() -> None:
    op.execute("""
    CREATE OR REPLACE FUNCTION tenant_directory_sync() RETURNS trigger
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
    op.execute("DROP INDEX tenants_one_open_application")
    op.execute("ALTER TABLE tenant_directory DROP COLUMN requester_email_domain")
    op.execute("ALTER TABLE tenant_directory DROP COLUMN name")
    op.execute("ALTER TABLE tenants DROP COLUMN requester_email")
