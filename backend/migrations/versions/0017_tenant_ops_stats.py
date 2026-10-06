"""Operatör konsolu için kurum başına SAYILAR (ADR-029)

Revision ID: 0017
Revises: 0016

Konsol tüm kurumları listeler: kullanıcı / koleksiyon / doküman / asistan sayısı, son etkinlik zamanı ve LiteLLM
takımı (kullanım sorgusu için). Müşteri içeriği (ad, metin, e-posta) DÖNMEZ. RLS atlanmaz: fonksiyon her kurum için
`app.tenant_id` bağlamını kurup o kurumun satırlarını sayar (tablolar FORCE RLS). Yalnızca hisar_ops çağırabilir.
"""
from alembic import op

revision = "0017"
down_revision = "0016"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    CREATE FUNCTION tenant_ops_stats()
    RETURNS TABLE (tenant_id uuid, litellm_team_id text, n_users bigint, n_collections bigint,
                   n_documents bigint, n_assistants bigint, last_activity timestamptz)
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
        SELECT max(a.created_at) INTO last_activity FROM audit_log a;
        RETURN NEXT;
      END LOOP;
      PERFORM set_config('app.tenant_id', coalesce(previous, ''), true);
    END $$
    """)
    op.execute("REVOKE ALL ON FUNCTION tenant_ops_stats() FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION tenant_ops_stats() TO hisar_ops")


def downgrade() -> None:
    op.execute("DROP FUNCTION tenant_ops_stats()")
