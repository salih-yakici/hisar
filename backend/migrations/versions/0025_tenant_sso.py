"""Kurum SSO'su (ADR-034): kurum sihirbazla ister, operatör onaylar, Keycloak'a ops-api uygular

Revision ID: 0025
Revises: 0024

tenant_sso: kurum başına tek satır. Bağlantı (protokol, sağlayıcı, meta veri adresi, OIDC istemci kimliği), alan
adı + DNS doğrulama değeri, grup eşlemesi. `status` isteğin durumu (draft → submitted → approved | rejected);
`live` Keycloak'ta kimlik sağlayıcının kurulu olduğu — onaylı bağlantı yeni istek beklerken de çalışmaya devam
eder. OIDC istemci sırrı yalnızca onay bekleyen istekte durur, uygulanınca ya da reddedilince silinir; hisar_ro'ya
kapalı. Alan adı kurumlar arasında tekil (bir alan tek kuruma yönlenir).
tenant_sso_queue(): bekleyen ve canlı istekler — sır ve grup eşlemesi dönmez; yalnızca hisar_ops.
"""
from alembic import op

revision = "0025"
down_revision = "0024"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("""
    CREATE TABLE tenant_sso (
      tenant_id           uuid PRIMARY KEY REFERENCES tenants(id) ON DELETE CASCADE,
      protocol            text NOT NULL CHECK (protocol IN ('oidc', 'saml')),
      provider            text NOT NULL CHECK (provider IN ('entra', 'adfs', 'google', 'okta', 'other')),
      metadata_url        text NOT NULL CHECK (length(metadata_url) BETWEEN 8 AND 300),
      client_id           text CHECK (length(client_id) <= 200),
      client_secret       text CHECK (length(client_secret) <= 500),
      domain              text NOT NULL CHECK (domain ~ '^[a-z0-9.-]{3,253}$'),
      domain_token        text NOT NULL CHECK (domain_token ~ '^[A-Za-z0-9_-]{20,64}$'),
      domain_verified_at  timestamptz,
      email_claim         text NOT NULL CHECK (length(email_claim) BETWEEN 1 AND 200),
      group_claim         text NOT NULL CHECK (length(group_claim) BETWEEN 1 AND 200),
      group_map           jsonb NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(group_map) = 'object'),
      status              text NOT NULL DEFAULT 'draft'
                          CHECK (status IN ('draft', 'submitted', 'approved', 'rejected')),
      live                boolean NOT NULL DEFAULT false,
      enabled             boolean NOT NULL DEFAULT true,
      submitted_by        text,
      submitted_at        timestamptz,
      reviewed_by         text,
      reviewed_at         timestamptz,
      review_note         text CHECK (length(review_note) <= 300),
      updated_at          timestamptz NOT NULL DEFAULT now()
    )""")
    op.execute("CREATE UNIQUE INDEX tenant_sso_domain ON tenant_sso (domain)")
    op.execute("ALTER TABLE tenant_sso ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE tenant_sso FORCE ROW LEVEL SECURITY")
    op.execute(f"""CREATE POLICY tenant_sso_tenant ON tenant_sso
                   USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")
    op.execute("REVOKE ALL ON tenant_sso FROM hisar_ro")
    op.execute("""
    CREATE FUNCTION tenant_sso_queue()
    RETURNS TABLE (tenant_id uuid, protocol text, provider text, domain text, status text, live boolean,
                   enabled boolean, submitted_by text, submitted_at timestamptz, updated_at timestamptz)
    LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
    #variable_conflict use_column
    DECLARE
      t uuid;
      previous text := current_setting('app.tenant_id', true);
    BEGIN
      FOR t IN SELECT d.tenant_id FROM tenant_directory d LOOP
        PERFORM set_config('app.tenant_id', t::text, true);
        RETURN QUERY
          SELECT s.tenant_id, s.protocol, s.provider, s.domain, s.status, s.live, s.enabled,
                 s.submitted_by, s.submitted_at, s.updated_at
            FROM tenant_sso s
           WHERE s.tenant_id = t AND (s.status = 'submitted' OR s.live);
      END LOOP;
      PERFORM set_config('app.tenant_id', coalesce(previous, ''), true);
    END $$
    """)
    op.execute("REVOKE ALL ON FUNCTION tenant_sso_queue() FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION tenant_sso_queue() TO hisar_ops")


def downgrade() -> None:
    op.execute("DROP FUNCTION tenant_sso_queue()")
    op.execute("DROP TABLE tenant_sso")
