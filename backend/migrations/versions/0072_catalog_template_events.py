"""Şablon kataloğu: operatör işlem kaydı ve kullanım sayısı (SK adım 3, ADR-080)

Revision ID: 0072
Revises: 0071

`catalog_template_events`: kiracısız operatör işlemlerinin denetim kaydı (kim, şablon, işlem, sürüm, hedef türü ve
kurum sayısı, gerekçe; şablon içeriği yok). Yalnızca eklenir: `hisar_ops` INSERT + SELECT, güncelleme / silme yok;
`hisar_app` ve `hisar_ro` görmez. `catalog_template_usage()`: kurum başına şablondan kurulmuş asistan SAYISI
(`assistant_ops_health` deseni: kurum bağlamı döngüsü, RLS atlanmaz); yalnızca `hisar_ops` çağırır.
"""
from alembic import op

revision = "0072"
down_revision = "0071"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    CREATE TABLE catalog_template_events (
      id        bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
      slug      text NOT NULL REFERENCES catalog_templates(slug) ON DELETE CASCADE,
      action    text NOT NULL CHECK (action IN ('draft_saved', 'published', 'audience_changed', 'withdrawn')),
      version   integer CHECK (version >= 1),
      audience  text CHECK (audience IN ('all', 'selected')),
      tenants   integer CHECK (tenants >= 0),
      actor     text NOT NULL CHECK (length(actor) BETWEEN 1 AND 200),
      reason    text CHECK (length(reason) <= 500),
      at        timestamptz NOT NULL DEFAULT now()
    )""")
    op.execute("CREATE INDEX catalog_template_events_slug ON catalog_template_events (slug, at DESC)")
    op.execute("REVOKE ALL ON catalog_template_events FROM hisar_app, hisar_ro")
    op.execute("GRANT SELECT, INSERT ON catalog_template_events TO hisar_ops")
    op.execute("""
    CREATE FUNCTION catalog_template_usage()
    RETURNS TABLE (template_slug text, assistants bigint)
    LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
    #variable_conflict use_column
    DECLARE
      t uuid;
      previous text := current_setting('app.tenant_id', true);
    BEGIN
      FOR t IN SELECT d.tenant_id FROM tenant_directory d LOOP
        PERFORM set_config('app.tenant_id', t::text, true);
        RETURN QUERY
          SELECT a.template_slug, count(*)
            FROM assistants a
           WHERE a.tenant_id = t AND a.template_slug IS NOT NULL AND a.archived_at IS NULL
           GROUP BY a.template_slug;
      END LOOP;
      PERFORM set_config('app.tenant_id', coalesce(previous, ''), true);
    END $$
    """)
    op.execute("REVOKE ALL ON FUNCTION catalog_template_usage() FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION catalog_template_usage() TO hisar_ops")


def downgrade() -> None:
    op.execute("DROP FUNCTION catalog_template_usage()")
    op.execute("DROP TABLE catalog_template_events")
