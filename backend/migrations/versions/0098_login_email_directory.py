"""Girişte kurum bulma (YT1, ADR-092: kurum başına realm)

Revision ID: 0098
Revises: 0097

Kurum kendi Keycloak realm'inde olduğu için portal kişiyi doğru realm'e göndermeden önce kurumu bilmeli (TL: "e-posta
ile bul"). `users` ve `tenant_sso` RLS'e tabi: kurumu bilmeden okunamaz. İki iz:
- `tenant_members` izdüşümüne küçük harfli e-posta (tetikleyici besler; `users.email` değişince de).
- `tenant_for_login_email(e-posta)` (SECURITY DEFINER): önce kayıtlı kullanıcının kurumu (izdüşüm), yoksa etkin
  kurumların doğrulanmış ve çalışan SSO alan adı. Yalnızca kurumun kısa adını döner (ayrıntı sızmaz); bulamazsa boş
  (portal başvuru realm'ine gönderir).
"""
from alembic import op

revision = "0098"
down_revision = "0097"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE tenant_members ADD COLUMN email_lower text")
    op.execute("CREATE INDEX tenant_members_email ON tenant_members (email_lower)")
    op.execute("""
    CREATE OR REPLACE FUNCTION tenant_members_sync() RETURNS trigger
    LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
    BEGIN
      IF TG_OP IN ('UPDATE', 'DELETE') THEN
        DELETE FROM tenant_members WHERE idp_subject = OLD.idp_subject AND tenant_id = OLD.tenant_id;
      END IF;
      IF TG_OP IN ('INSERT', 'UPDATE') THEN
        -- Başka kiracıda üyeyse birincil anahtar ihlali: user_in_other_tenant (ADR-015 madde 4)
        INSERT INTO tenant_members (idp_subject, tenant_id, email_lower)
        VALUES (NEW.idp_subject, NEW.tenant_id, lower(NEW.email));
      END IF;
      RETURN NULL;
    END $$
    """)
    op.execute("DROP TRIGGER users_members_sync ON users")
    op.execute("""
    CREATE TRIGGER users_members_sync AFTER INSERT OR UPDATE OF idp_subject, tenant_id, email OR DELETE ON users
    FOR EACH ROW EXECUTE FUNCTION tenant_members_sync()
    """)
    # Var olan üyeler: e-posta izdüşüme (tetikleyici yalnızca yeni değişiklikte)
    op.execute("""
    DO $$
    DECLARE t uuid;
    BEGIN
      FOR t IN SELECT tenant_id FROM tenant_directory LOOP
        PERFORM set_config('app.tenant_id', t::text, true);
        UPDATE tenant_members m SET email_lower = lower(u.email)
          FROM users u WHERE u.tenant_id = t AND u.idp_subject = m.idp_subject AND m.tenant_id = t;
      END LOOP;
      PERFORM set_config('app.tenant_id', '', true);
    END $$
    """)
    op.execute("""
    CREATE FUNCTION tenant_for_login_email(p_email text)
    RETURNS text
    LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = public, pg_temp AS $$
    DECLARE
      v_slug text;
      t uuid;
      v_domain text := lower(split_part(p_email, '@', 2));
      previous text := current_setting('app.tenant_id', true);
    BEGIN
      SELECT d.slug INTO v_slug
        FROM tenant_members m JOIN tenant_directory d ON d.tenant_id = m.tenant_id
       WHERE m.email_lower = lower(p_email) AND d.status IN ('active', 'provisioning', 'suspended')
       LIMIT 1;
      IF v_slug IS NOT NULL OR v_domain = '' THEN
        RETURN v_slug;
      END IF;
      FOR t IN SELECT d.tenant_id FROM tenant_directory d WHERE d.status IN ('active', 'suspended') LOOP
        PERFORM set_config('app.tenant_id', t::text, true);
        SELECT d.slug INTO v_slug
          FROM tenant_sso s JOIN tenant_directory d ON d.tenant_id = s.tenant_id
         WHERE s.tenant_id = t AND s.domain = v_domain AND s.domain_verified_at IS NOT NULL AND s.live AND s.enabled
         LIMIT 1;
        EXIT WHEN v_slug IS NOT NULL;
      END LOOP;
      PERFORM set_config('app.tenant_id', coalesce(previous, ''), true);
      RETURN v_slug;
    END $$
    """)
    op.execute("REVOKE ALL ON FUNCTION tenant_for_login_email(text) FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION tenant_for_login_email(text) TO hisar_app")


def downgrade() -> None:
    op.execute("DROP FUNCTION tenant_for_login_email(text)")
    op.execute("DROP TRIGGER users_members_sync ON users")
    op.execute("""
    CREATE OR REPLACE FUNCTION tenant_members_sync() RETURNS trigger
    LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
    BEGIN
      IF TG_OP IN ('UPDATE', 'DELETE') THEN
        DELETE FROM tenant_members WHERE idp_subject = OLD.idp_subject AND tenant_id = OLD.tenant_id;
      END IF;
      IF TG_OP IN ('INSERT', 'UPDATE') THEN
        INSERT INTO tenant_members (idp_subject, tenant_id) VALUES (NEW.idp_subject, NEW.tenant_id);
      END IF;
      RETURN NULL;
    END $$
    """)
    op.execute("""
    CREATE TRIGGER users_members_sync AFTER INSERT OR UPDATE OF idp_subject, tenant_id OR DELETE ON users
    FOR EACH ROW EXECUTE FUNCTION tenant_members_sync()
    """)
    op.execute("DROP INDEX tenant_members_email")
    op.execute("ALTER TABLE tenant_members DROP COLUMN email_lower")
