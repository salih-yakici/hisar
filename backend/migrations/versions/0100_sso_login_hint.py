"""Girişte SSO yönlendirmesi (YT1, ADR-092: SSO kurum realm'inde)

Revision ID: 0100
Revises: 0099

Kurum realm'inde organizasyon yok; e-posta alan adı kurumun canlı SSO alan adıysa portal Keycloak'a `kc_idp_hint`
verir ve kişi doğrudan kurumun sağlayıcısına gider. `sso_tenant_for_email(e-posta)` (SECURITY DEFINER; `tenant_sso`
RLS'e tabi): doğrulanmış, canlı ve açık SSO alan adının kurumunun kısa adı; yoksa boş.
"""
from alembic import op

revision = "0100"
down_revision = "0099"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    CREATE FUNCTION sso_tenant_for_email(p_email text)
    RETURNS text
    LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = public, pg_temp AS $$
    DECLARE
      v_slug text;
      t uuid;
      v_domain text := lower(split_part(p_email, '@', 2));
      previous text := current_setting('app.tenant_id', true);
    BEGIN
      IF v_domain = '' THEN
        RETURN NULL;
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
    op.execute("REVOKE ALL ON FUNCTION sso_tenant_for_email(text) FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION sso_tenant_for_email(text) TO hisar_app")


def downgrade() -> None:
    op.execute("DROP FUNCTION sso_tenant_for_email(text)")
