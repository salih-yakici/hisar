"""Kurum fiyatı ve aylık bütçe (ADR-030)

Revision ID: 0018
Revises: 0017

tenant_billing: kurum çarpanı (kurum fiyatı = liste fiyatı × çarpan; 0,8 = %20 indirim) ve aylık bütçe (kurumun
ödediği birimde; boş = sınırsız). Satır yoksa çarpan 1, bütçe yok.
- hisar_app yalnızca OKUR (portal kurumun fiyatıyla gösterir); yazma yalnızca set_tenant_billing() ile ve onu yalnızca
  hisar_ops (operatör konsolu / CLI) çağırabilir: portal-api'de bir açık kurumun kendi indirimini değiştiremez.
  Fonksiyon aynı işlemde denetim kaydı yazar.
- tenant_ops_stats() çarpanı ve bütçeyi de döner (konsol listesi).
"""
from alembic import op

revision = "0018"
down_revision = "0017"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"

_STATS = """
CREATE FUNCTION tenant_ops_stats()
RETURNS TABLE (tenant_id uuid, litellm_team_id text, n_users bigint, n_collections bigint,
               n_documents bigint, n_assistants bigint, last_activity timestamptz{extra})
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
DECLARE
  t uuid;
  previous text := current_setting('app.tenant_id', true);
BEGIN
  FOR t IN SELECT d.tenant_id FROM tenant_directory d ORDER BY d.created_at LOOP
    PERFORM set_config('app.tenant_id', t::text, true);
    tenant_id := t;
    SELECT x.litellm_team_id INTO litellm_team_id FROM tenants x;
    SELECT count(*) INTO n_users FROM users;
    SELECT count(*) INTO n_collections FROM collections;
    SELECT count(*) INTO n_documents FROM documents;
    SELECT count(*) INTO n_assistants FROM assistants;
    SELECT max(a.created_at) INTO last_activity FROM audit_log a;{billing}
    RETURN NEXT;
  END LOOP;
  PERFORM set_config('app.tenant_id', coalesce(previous, ''), true);
END $$
"""


def _stats(with_billing: bool) -> str:  # noqa: FBT001 DZ2 taban (ADR-094)
    if not with_billing:
        return _STATS.format(extra="", billing="")
    return _STATS.format(
        extra=", price_factor numeric, monthly_budget numeric",
        billing="""
    price_factor := 1; monthly_budget := NULL;
    SELECT b.price_factor, b.monthly_budget INTO price_factor, monthly_budget FROM tenant_billing b;
    price_factor := coalesce(price_factor, 1);""")


def upgrade() -> None:
    op.execute("""
    CREATE TABLE tenant_billing (
      tenant_id       uuid PRIMARY KEY REFERENCES tenants(id) ON DELETE CASCADE,
      price_factor    numeric(6,4) NOT NULL DEFAULT 1 CHECK (price_factor > 0 AND price_factor <= 10),
      monthly_budget  numeric(14,2) CHECK (monthly_budget >= 0),
      updated_by      text,
      updated_at      timestamptz NOT NULL DEFAULT now()
    )""")
    op.execute("ALTER TABLE tenant_billing ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE tenant_billing FORCE ROW LEVEL SECURITY")
    op.execute(f"""CREATE POLICY tenant_billing_tenant ON tenant_billing
                   USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")
    op.execute("REVOKE INSERT, UPDATE, DELETE ON tenant_billing FROM hisar_app")
    op.execute("GRANT SELECT ON tenant_billing TO hisar_ro")

    op.execute("""
    CREATE FUNCTION set_tenant_billing(t uuid, factor numeric, budget numeric, actor text) RETURNS void
    LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
    DECLARE
      previous text := current_setting('app.tenant_id', true);
    BEGIN
      IF NOT EXISTS (SELECT 1 FROM tenant_directory d WHERE d.tenant_id = t) THEN
        RAISE EXCEPTION 'kurum yok' USING ERRCODE = 'P0002';
      END IF;
      PERFORM set_config('app.tenant_id', t::text, true);
      INSERT INTO tenant_billing (tenant_id, price_factor, monthly_budget, updated_by, updated_at)
      VALUES (t, factor, budget, actor, now())
      ON CONFLICT (tenant_id) DO UPDATE
        SET price_factor = EXCLUDED.price_factor, monthly_budget = EXCLUDED.monthly_budget,
            updated_by = EXCLUDED.updated_by, updated_at = now();
      INSERT INTO audit_log (tenant_id, actor_type, action, detail)
      VALUES (t, 'system', 'tenant.billing_changed',
              jsonb_build_object('by', actor, 'price_factor', factor, 'monthly_budget', budget));
      PERFORM set_config('app.tenant_id', coalesce(previous, ''), true);
    END $$
    """)
    op.execute("REVOKE ALL ON FUNCTION set_tenant_billing(uuid, numeric, numeric, text) FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION set_tenant_billing(uuid, numeric, numeric, text) TO hisar_ops")

    op.execute("DROP FUNCTION tenant_ops_stats()")
    op.execute(_stats(with_billing=True))
    op.execute("REVOKE ALL ON FUNCTION tenant_ops_stats() FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION tenant_ops_stats() TO hisar_ops")


def downgrade() -> None:
    op.execute("DROP FUNCTION tenant_ops_stats()")
    op.execute(_stats(with_billing=False))
    op.execute("REVOKE ALL ON FUNCTION tenant_ops_stats() FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION tenant_ops_stats() TO hisar_ops")
    op.execute("DROP FUNCTION set_tenant_billing(uuid, numeric, numeric, text)")
    op.execute("DROP TABLE tenant_billing")
