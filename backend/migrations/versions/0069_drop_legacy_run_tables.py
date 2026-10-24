"""Eski koşu tabloları silinir (TB5.1, ANAYASA §15.25)

Revision ID: 0069
Revises: 0068

`assistant_runs` (göç 0020, 0021, 0043) ve `api_runs` (göç 0039): H20 adım 7'den (göç 0055, `runs`) beri okunmaz,
yazılmaz (§7.9 ekle → dağıt → kaldır). Bağlı görünüm ya da yabancı anahtar yok; veri taşınmaz (koşu izi `runs`'ta,
saklama süresi zaten dolmuş eski kayıtlar).
"""
from alembic import op

revision = "0069"
down_revision = "0068"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("DROP TABLE assistant_runs")
    op.execute("DROP TABLE api_runs")


def downgrade() -> None:
    # Tablolar boş olarak geri gelir (silinmeden önceki son şema)
    op.execute("""
    CREATE TABLE api_runs (
      tenant_id       uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
      id              uuid NOT NULL DEFAULT gen_random_uuid(),
      key_ref         text NOT NULL CHECK (key_ref ~ '^[0-9a-f]{24}$'),
      key_alias       text,
      model           text NOT NULL CHECK (length(model) BETWEEN 1 AND 120),
      status          text NOT NULL CHECK (status IN ('queued', 'running', 'requires_action', 'completed', 'failed',
                                                      'cancelled')),
      input           jsonb NOT NULL,
      output          jsonb,
      required_action jsonb,
      error_code      text,
      created_at      timestamptz NOT NULL DEFAULT now(),
      updated_at      timestamptz NOT NULL DEFAULT now(),
      PRIMARY KEY (tenant_id, id)
    )""")
    op.execute("CREATE INDEX api_runs_created ON api_runs (created_at)")
    op.execute("CREATE INDEX api_runs_status ON api_runs (status) WHERE status IN ('queued', 'running')")
    op.execute("""
    CREATE TABLE assistant_runs (
      tenant_id         uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
      id                uuid NOT NULL,
      assistant_slug    text NOT NULL CHECK (length(assistant_slug) BETWEEN 1 AND 80),
      channel           text NOT NULL CHECK (channel IN ('portal', 'api', 'embed', 'eval', 'preview')),
      started_at        timestamptz NOT NULL,
      duration_ms       integer NOT NULL CHECK (duration_ms >= 0),
      outcome           text NOT NULL CHECK (outcome IN ('answered', 'not_found', 'error')),
      error_code        text CHECK (length(error_code) <= 60),
      error_category    text CHECK (error_category IN ('limit', 'guard', 'context', 'timeout', 'model', 'search',
                                                       'internal')),
      guard_rule        text CHECK (guard_rule ~ '^[A-Za-z0-9_]{1,24}$'),
      tool_calls        jsonb NOT NULL DEFAULT '[]'::jsonb,
      request_id        text CHECK (request_id ~ '^[0-9a-f]{32}$'),
      prompt_tokens     integer NOT NULL DEFAULT 0,
      completion_tokens integer NOT NULL DEFAULT 0,
      context_tokens    integer NOT NULL DEFAULT 0 CHECK (context_tokens >= 0),
      history_dropped   integer NOT NULL DEFAULT 0 CHECK (history_dropped >= 0),
      model_role        text CHECK (model_role ~ '^[a-z]{1,16}$'),
      turns             integer NOT NULL DEFAULT 0 CHECK (turns >= 0),
      retries           integer NOT NULL DEFAULT 0 CHECK (retries >= 0),
      fallback_used     boolean NOT NULL DEFAULT false,
      finish            text CHECK (finish IN ('answered', 'not_found', 'empty', 'turn_limit', 'approval', 'error')),
      timeline          jsonb NOT NULL DEFAULT '[]'::jsonb
                        CHECK (jsonb_typeof(timeline) = 'array' AND jsonb_array_length(timeline) <= 200),
      api_run_id        uuid,
      CHECK ((outcome = 'error') = (error_code IS NOT NULL)),
      PRIMARY KEY (tenant_id, id)
    )""")
    op.execute("CREATE INDEX assistant_runs_recent ON assistant_runs (tenant_id, started_at DESC)")
    op.execute("CREATE INDEX assistant_runs_slug ON assistant_runs (tenant_id, assistant_slug, started_at DESC)")
    for table in ("api_runs", "assistant_runs"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(f"""CREATE POLICY {table}_tenant ON {table}
                       USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")
    op.execute("REVOKE ALL ON api_runs FROM hisar_ro")
    op.execute("REVOKE UPDATE ON assistant_runs FROM hisar_app")
