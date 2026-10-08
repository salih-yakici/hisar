"""Operatör: kurumlar arası asistan sağlığı (ADR-032)

Revision ID: 0023
Revises: 0022

assistant_ops_health(since): kurum + asistan başına yalnızca SAYILAR (çağrı, bulamadım, hata, bizim tarafımızdaki
hata, ort./p95 süre, ort. bağlam). İçerik, kullanıcı ve istek kimliği dönmez. SECURITY DEFINER, kurum kurum
RLS bağlamı (tenant_ops_stats deseni); yalnızca hisar_ops çağırır. Değerlendirme koşuları hariç.
"""
from alembic import op

revision = "0023"
down_revision = "0022"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    CREATE FUNCTION assistant_ops_health(since timestamptz)
    RETURNS TABLE (tenant_id uuid, assistant_slug text, assistant_name text, runs bigint, answered bigint,
                   not_found bigint, errors bigint, our_errors bigint, avg_ms integer, p95_ms integer,
                   avg_context_tokens integer)
    LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
    #variable_conflict use_column
    DECLARE
      t uuid;
      previous text := current_setting('app.tenant_id', true);
    BEGIN
      FOR t IN SELECT d.tenant_id FROM tenant_directory d LOOP
        PERFORM set_config('app.tenant_id', t::text, true);
        RETURN QUERY
          SELECT t, r.assistant_slug, max(a.name),
                 count(*), count(*) FILTER (WHERE r.outcome = 'answered'),
                 count(*) FILTER (WHERE r.outcome = 'not_found'), count(*) FILTER (WHERE r.outcome = 'error'),
                 count(*) FILTER (WHERE r.error_category IN ('internal', 'model', 'timeout', 'search')),
                 round(avg(r.duration_ms))::integer,
                 round(percentile_cont(0.95) WITHIN GROUP (ORDER BY r.duration_ms))::integer,
                 coalesce(round(avg(r.context_tokens) FILTER (WHERE r.context_tokens > 0))::integer, 0)
            FROM assistant_runs r
            LEFT JOIN assistants a ON a.tenant_id = r.tenant_id AND a.slug = r.assistant_slug
           WHERE r.tenant_id = t AND r.channel <> 'eval' AND r.started_at >= since
           GROUP BY r.assistant_slug;
      END LOOP;
      PERFORM set_config('app.tenant_id', coalesce(previous, ''), true);
    END $$
    """)
    op.execute("REVOKE ALL ON FUNCTION assistant_ops_health(timestamptz) FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION assistant_ops_health(timestamptz) TO hisar_ops")


def downgrade() -> None:
    op.execute("DROP FUNCTION assistant_ops_health(timestamptz)")
