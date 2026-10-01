"""Kiracı üyeliği dizini: üyeliğin doğruluk kaynağı users tablosu (ADR-015)

Revision ID: 0004
Revises: 0003

tenant_members, users'ın tetikleyiciyle beslenen izdüşümüdür (tenant_directory
kalıbı, ADR-014). Birincil anahtar idp_subject: bir kullanıcı tek kiracıda.
Girişte kiracı tenant_for_subject ile çözülür; organizasyon talebi üyelik vermez.

Var olan users satırları için geri doldurma YOK: hisar_owner FORCE yüzünden users'ı
bağlamsız göremez ve bu göç anında üretim verisi yok. Veri varken çalıştırılacaksa
geri doldurma süper kullanıcıyla ayrı yapılmalı.
"""
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    CREATE TABLE tenant_members (
      idp_subject  text PRIMARY KEY,
      tenant_id    uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE
    )
    """)
    op.execute("CREATE INDEX tenant_members_tenant ON tenant_members (tenant_id)")
    op.execute("REVOKE ALL ON tenant_members FROM hisar_app")

    op.execute("""
    CREATE FUNCTION tenant_members_sync() RETURNS trigger
    LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
    BEGIN
      IF TG_OP IN ('UPDATE', 'DELETE') THEN
        DELETE FROM tenant_members WHERE idp_subject = OLD.idp_subject AND tenant_id = OLD.tenant_id;
      END IF;
      IF TG_OP IN ('INSERT', 'UPDATE') THEN
        -- Başka kiracıda üyeyse birincil anahtar ihlali: user_in_other_tenant (ADR-015 madde 4)
        INSERT INTO tenant_members (idp_subject, tenant_id) VALUES (NEW.idp_subject, NEW.tenant_id);
      END IF;
      RETURN NULL;
    END $$
    """)
    op.execute("""
    CREATE TRIGGER users_members_sync AFTER INSERT OR UPDATE OF idp_subject, tenant_id OR DELETE ON users
    FOR EACH ROW EXECUTE FUNCTION tenant_members_sync()
    """)

    op.execute("""
    CREATE FUNCTION tenant_for_subject(p_sub text)
    RETURNS TABLE (tenant_id uuid, status text)
    LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_temp AS $$
      SELECT m.tenant_id, d.status
      FROM tenant_members m JOIN tenant_directory d ON d.tenant_id = m.tenant_id
      WHERE m.idp_subject = p_sub AND d.status IN ('active', 'provisioning', 'suspended')
    $$
    """)
    op.execute("REVOKE ALL ON FUNCTION tenant_for_subject(text) FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION tenant_for_subject(text) TO hisar_app")
    op.execute("REVOKE ALL ON FUNCTION tenant_members_sync() FROM PUBLIC")


def downgrade() -> None:
    op.execute("DROP FUNCTION tenant_for_subject(text)")
    op.execute("DROP TRIGGER users_members_sync ON users")
    op.execute("DROP FUNCTION tenant_members_sync()")
    op.execute("DROP TABLE tenant_members")
