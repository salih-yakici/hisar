"""Tek koşu tablosu `runs` (H20 adım 7, K6; harness): asistan koşu özeti + çalıştırma API'si kaydı

Revision ID: 0055
Revises: 0054

Her satır bir çalıştırma (LangGraph run). Portal / gömme / değerlendirme / önizleme koşusu bitince tek satır (özet).
`/v1/runs` nesnesi ilk çalıştırmanın satırıdır (girdi, çıktı, yaşam döngüsü); onaydan sonraki devam ayrı satır,
`parent_id` ile bağlı (bugünkü `api_run_id` bağı). Durumlar Agent Protocol'ünkiler (pending, running, interrupted,
success, error); `/v1/runs` dışarıya kendi adlarıyla gösterir.

- Biten koşu (success / error) değiştirilemez (tetikleyici; `assistant_runs`'ın "yalnızca eklenir" güvencesi).
- `hisar_ro` yalnızca içeriksiz özet sütunlarını okur (sütun yetkisi); girdi / çıktı / bekleyen işlem kapalı.
- Veri taşınır: `api_runs` → üst satırlar, `assistant_runs` → satırlar (`api_run_id` → `parent_id`).
- `assistant_ops_health` yeni tablodan. Eski iki tablo okunmaz, yazılmaz; sonraki aşamanın göçünde silinir (§7.9).
"""
from alembic import op

revision = "0055"
down_revision = "0054"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"
_SUMMARY = ("tenant_id, id, parent_id, thread_id, assistant_slug, channel, status, model, error_code, error_category, "
            "guard_rule, tool_calls, request_id, prompt_tokens, completion_tokens, context_tokens, history_dropped, "
            "model_role, turns, retries, fallback_used, finish, timeline, started_at, duration_ms, outcome, "
            "created_at, updated_at")


def upgrade() -> None:
    op.execute("""
    CREATE TABLE runs (
      tenant_id          uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
      id                 uuid NOT NULL DEFAULT gen_random_uuid(),
      parent_id          uuid,                      -- onay sonrası devam: /v1/runs nesnesinin satırı
      thread_id          uuid,                      -- Agent Protocol thread'i (H20 adım 8)
      status             text NOT NULL CHECK (status IN ('pending', 'running', 'interrupted', 'success', 'error')),
      assistant_slug     text CHECK (length(assistant_slug) BETWEEN 1 AND 80),
      channel            text CHECK (channel IN ('portal', 'api', 'embed', 'eval', 'preview')),
      -- çalıştırma API'si (ADR-046): yalnızca başlatan anahtar görür
      key_ref            text CHECK (key_ref ~ '^[0-9a-f]{24}$'),
      key_alias          text,
      model              text CHECK (length(model) BETWEEN 1 AND 120),
      input              jsonb,
      output             jsonb,
      required_action    jsonb,
      error_code         text CHECK (length(error_code) <= 60),
      -- koşu özeti (ADR-031, ADR-050): içeriksiz
      started_at         timestamptz,
      duration_ms        integer CHECK (duration_ms >= 0),
      outcome            text CHECK (outcome IN ('answered', 'not_found', 'error')),
      error_category     text CHECK (error_category IN ('limit', 'guard', 'context', 'timeout', 'model', 'search',
                                                        'internal')),
      guard_rule         text CHECK (guard_rule ~ '^[A-Za-z0-9_]{1,24}$'),
      tool_calls         jsonb NOT NULL DEFAULT '[]',
      request_id         text CHECK (request_id ~ '^[0-9a-f]{32}$'),
      prompt_tokens      integer NOT NULL DEFAULT 0,
      completion_tokens  integer NOT NULL DEFAULT 0,
      context_tokens     integer NOT NULL DEFAULT 0 CHECK (context_tokens >= 0),
      history_dropped    integer NOT NULL DEFAULT 0 CHECK (history_dropped >= 0),
      model_role         text CHECK (model_role ~ '^[a-z]{1,16}$'),
      turns              integer NOT NULL DEFAULT 0 CHECK (turns >= 0),
      retries            integer NOT NULL DEFAULT 0 CHECK (retries >= 0),
      fallback_used      boolean NOT NULL DEFAULT false,
      finish             text CHECK (finish IN ('answered', 'not_found', 'empty', 'turn_limit', 'approval', 'error')),
      timeline           jsonb NOT NULL DEFAULT '[]' CHECK (jsonb_typeof(timeline) = 'array'
                                                            AND jsonb_array_length(timeline) <= 200),
      created_at         timestamptz NOT NULL DEFAULT now(),
      updated_at         timestamptz NOT NULL DEFAULT now(),
      PRIMARY KEY (tenant_id, id),
      CHECK (outcome IS DISTINCT FROM 'error' OR error_code IS NOT NULL)
    )""")
    op.execute("CREATE INDEX runs_recent ON runs (tenant_id, started_at DESC)")
    op.execute("CREATE INDEX runs_slug ON runs (tenant_id, assistant_slug, started_at DESC)")
    op.execute("CREATE INDEX runs_created ON runs (created_at)")
    op.execute("CREATE INDEX runs_active ON runs (status) WHERE status IN ('pending', 'running')")
    op.execute("CREATE INDEX runs_parent ON runs (tenant_id, parent_id) WHERE parent_id IS NOT NULL")
    op.execute("ALTER TABLE runs ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE runs FORCE ROW LEVEL SECURITY")
    op.execute(f"""CREATE POLICY runs_tenant ON runs
                   USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")
    op.execute("REVOKE ALL ON runs FROM hisar_ro")
    op.execute(f"GRANT SELECT ({_SUMMARY}) ON runs TO hisar_ro")
    op.execute("""
    CREATE FUNCTION runs_finished_immutable() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
      IF OLD.status IN ('success', 'error') THEN
        RAISE EXCEPTION 'biten koşu değiştirilemez' USING ERRCODE = 'check_violation';
      END IF;
      NEW.updated_at := now();
      RETURN NEW;
    END $$""")
    op.execute("CREATE TRIGGER runs_finished_immutable BEFORE UPDATE ON runs "
               "FOR EACH ROW EXECUTE FUNCTION runs_finished_immutable()")
    # Veri: önce API koşuları (üst satırlar), sonra özetler (API'ye bağlıysa alt satır). RLS için kiracı kiracı.
    op.execute("""
    DO $$
    DECLARE t uuid;
    BEGIN
      FOR t IN SELECT tenant_ids() LOOP
        PERFORM set_config('app.tenant_id', t::text, true);
        INSERT INTO runs (tenant_id, id, status, assistant_slug, channel, key_ref, key_alias, model, input, output,
                          required_action, error_code, created_at, updated_at)
        SELECT tenant_id, id,
               CASE status WHEN 'queued' THEN 'pending' WHEN 'running' THEN 'running'
                           WHEN 'requires_action' THEN 'interrupted' WHEN 'completed' THEN 'success'
                           WHEN 'failed' THEN 'error' ELSE 'interrupted' END,
               left(substr(model, 11), 80), 'api', key_ref, key_alias, model, input, output, required_action,
               error_code, created_at, updated_at
          FROM api_runs WHERE tenant_id = t;
        INSERT INTO runs (tenant_id, id, parent_id, status, assistant_slug, channel, error_code, started_at,
                          duration_ms, outcome, error_category, guard_rule, tool_calls, request_id, prompt_tokens,
                          completion_tokens, context_tokens, history_dropped, model_role, turns, retries,
                          fallback_used, finish, timeline, created_at, updated_at)
        SELECT r.tenant_id, r.id, a.id,
               CASE WHEN r.finish = 'approval' THEN 'interrupted' WHEN r.outcome = 'error' THEN 'error'
                    ELSE 'success' END,
               r.assistant_slug, r.channel, r.error_code, r.started_at, r.duration_ms, r.outcome, r.error_category,
               r.guard_rule, r.tool_calls, r.request_id, r.prompt_tokens, r.completion_tokens, r.context_tokens,
               r.history_dropped, r.model_role, r.turns, r.retries, r.fallback_used, r.finish, r.timeline,
               r.started_at, r.started_at
          FROM assistant_runs r
          LEFT JOIN api_runs a ON a.tenant_id = r.tenant_id AND a.id = r.api_run_id
         WHERE r.tenant_id = t;
      END LOOP;
      PERFORM set_config('app.tenant_id', '', true);
    END $$""")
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
                    FROM runs r
                    LEFT JOIN assistants a ON a.tenant_id = r.tenant_id AND a.slug = r.assistant_slug
                   WHERE r.tenant_id = t AND r.outcome IS NOT NULL AND r.channel <> 'eval' AND r.started_at >= since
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
    op.execute("REVOKE ALL ON FUNCTION assistant_ops_health(timestamptz) FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION assistant_ops_health(timestamptz) TO hisar_ops")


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
    op.execute("REVOKE ALL ON FUNCTION assistant_ops_health(timestamptz) FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION assistant_ops_health(timestamptz) TO hisar_ops")
    op.execute("DROP TABLE runs")
    op.execute("DROP FUNCTION runs_finished_immutable()")
