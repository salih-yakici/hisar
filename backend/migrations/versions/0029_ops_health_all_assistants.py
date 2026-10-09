"""assistant_ops_health: memnuniyet bütün asistanlarda (ADR-038)

Revision ID: 0029
Revises: 0028

0027'de 👍 / 👎 yalnızca `assistants` tablosundaki asistanlara sayılıyordu. Genel asistan (konuşma hedefi `general`,
iki kimlik de boş) ve koleksiyon sohbeti (yerleşik doküman asistanı) koşu özetinde kendi slug'larıyla görünür; geri
bildirimleri de aynı slug'a sayılır. Gövde ve yetkiler 0027 ile aynı.
"""
from alembic import op

revision = "0029"
down_revision = "0028"
branch_labels = None
depends_on = None


def _grants() -> None:
    op.execute("REVOKE ALL ON FUNCTION assistant_ops_health(timestamptz) FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION assistant_ops_health(timestamptz) TO hisar_ops")


def upgrade() -> None:
    op.execute("DROP FUNCTION assistant_ops_health(timestamptz)")
    op.execute("""
    CREATE FUNCTION assistant_ops_health(since timestamptz)
    RETURNS TABLE (tenant_id uuid, assistant_slug text, assistant_name text, runs bigint, answered bigint,
                   not_found bigint, errors bigint, our_errors bigint, avg_ms integer, p95_ms integer,
                   avg_context_tokens integer, liked bigint, disliked bigint)
    LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
    #variable_conflict use_column
    DECLARE
      t uuid;
      previous text := current_setting('app.tenant_id', true);
    BEGIN
      FOR t IN SELECT d.tenant_id FROM tenant_directory d LOOP
        PERFORM set_config('app.tenant_id', t::text, true);
        RETURN QUERY
          SELECT t, h.slug, h.name, h.runs, h.answered, h.not_found, h.errors, h.our_errors, h.avg_ms, h.p95_ms,
                 h.avg_context_tokens, coalesce(fb.liked, 0), coalesce(fb.disliked, 0)
            FROM (SELECT r.assistant_slug AS slug, max(a.name) AS name,
                         count(*) AS runs, count(*) FILTER (WHERE r.outcome = 'answered') AS answered,
                         count(*) FILTER (WHERE r.outcome = 'not_found') AS not_found,
                         count(*) FILTER (WHERE r.outcome = 'error') AS errors,
                         count(*) FILTER (WHERE r.error_category IN ('internal', 'model', 'timeout', 'search'))
                           AS our_errors,
                         round(avg(r.duration_ms))::integer AS avg_ms,
                         round(percentile_cont(0.95) WITHIN GROUP (ORDER BY r.duration_ms))::integer AS p95_ms,
                         coalesce(round(avg(r.context_tokens) FILTER (WHERE r.context_tokens > 0))::integer, 0)
                           AS avg_context_tokens
                    FROM assistant_runs r
                    LEFT JOIN assistants a ON a.tenant_id = r.tenant_id AND a.slug = r.assistant_slug
                   WHERE r.tenant_id = t AND r.channel <> 'eval' AND r.started_at >= since
                   GROUP BY r.assistant_slug) h
            LEFT JOIN (SELECT coalesce(a.slug, CASE WHEN f.collection_id IS NOT NULL THEN 'dokuman-asistani'
                                                    ELSE 'genel-asistan' END) AS slug,
                              count(*) FILTER (WHERE f.rating = 1) AS liked,
                              count(*) FILTER (WHERE f.rating = -1) AS disliked
                         FROM message_feedback f
                         LEFT JOIN assistants a ON a.tenant_id = f.tenant_id AND a.id = f.assistant_id
                        WHERE f.tenant_id = t AND f.created_at >= since
                        GROUP BY 1) fb ON fb.slug = h.slug;
      END LOOP;
      PERFORM set_config('app.tenant_id', coalesce(previous, ''), true);
    END $$
    """)
    _grants()


def downgrade() -> None:
    op.execute("DROP FUNCTION assistant_ops_health(timestamptz)")
    op.execute("""
    CREATE FUNCTION assistant_ops_health(since timestamptz)
    RETURNS TABLE (tenant_id uuid, assistant_slug text, assistant_name text, runs bigint, answered bigint,
                   not_found bigint, errors bigint, our_errors bigint, avg_ms integer, p95_ms integer,
                   avg_context_tokens integer, liked bigint, disliked bigint)
    LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp AS $$
    #variable_conflict use_column
    DECLARE
      t uuid;
      previous text := current_setting('app.tenant_id', true);
    BEGIN
      FOR t IN SELECT d.tenant_id FROM tenant_directory d LOOP
        PERFORM set_config('app.tenant_id', t::text, true);
        RETURN QUERY
          SELECT t, h.slug, h.name, h.runs, h.answered, h.not_found, h.errors, h.our_errors, h.avg_ms, h.p95_ms,
                 h.avg_context_tokens, coalesce(fb.liked, 0), coalesce(fb.disliked, 0)
            FROM (SELECT r.assistant_slug AS slug, max(a.name) AS name,
                         count(*) AS runs, count(*) FILTER (WHERE r.outcome = 'answered') AS answered,
                         count(*) FILTER (WHERE r.outcome = 'not_found') AS not_found,
                         count(*) FILTER (WHERE r.outcome = 'error') AS errors,
                         count(*) FILTER (WHERE r.error_category IN ('internal', 'model', 'timeout', 'search'))
                           AS our_errors,
                         round(avg(r.duration_ms))::integer AS avg_ms,
                         round(percentile_cont(0.95) WITHIN GROUP (ORDER BY r.duration_ms))::integer AS p95_ms,
                         coalesce(round(avg(r.context_tokens) FILTER (WHERE r.context_tokens > 0))::integer, 0)
                           AS avg_context_tokens
                    FROM assistant_runs r
                    LEFT JOIN assistants a ON a.tenant_id = r.tenant_id AND a.slug = r.assistant_slug
                   WHERE r.tenant_id = t AND r.channel <> 'eval' AND r.started_at >= since
                   GROUP BY r.assistant_slug) h
            LEFT JOIN (SELECT a.slug AS slug, count(*) FILTER (WHERE f.rating = 1) AS liked,
                              count(*) FILTER (WHERE f.rating = -1) AS disliked
                         FROM message_feedback f
                         JOIN assistants a ON a.tenant_id = f.tenant_id AND a.id = f.assistant_id
                        WHERE f.tenant_id = t AND f.created_at >= since
                        GROUP BY a.slug) fb ON fb.slug = h.slug;
      END LOOP;
      PERFORM set_config('app.tenant_id', coalesce(previous, ''), true);
    END $$
    """)
    _grants()
