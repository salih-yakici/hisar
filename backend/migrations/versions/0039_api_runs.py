"""Çalıştırma API'si ve gömmede yazma (ADR-046)

Revision ID: 0039
Revises: 0038

api_runs: /v1/runs çalıştırmaları — durum (queued|running|requires_action|completed|failed|cancelled), girdi ve
  çıktı (içerik kurumun: RLS + FORCE, hisar_ro kapalı), bekleyen işlem. Yalnızca çalıştırmayı başlatan anahtar
  (key_ref: anahtar özetinin ilk 24 hanesi) okur ve karar verir. Saklama api_run_retention_days (süpürücü).
generated_files.run_id: dosya hangi çalıştırmanın (API'de indirme bu bağla).
assistant_embeds.write_enabled: kurum gömülü pencerede onaylı yazmaya izin verdi mi (varsayılan kapalı).
"""
from alembic import op

revision = "0039"
down_revision = "0038"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("""
    CREATE TABLE api_runs (
      tenant_id        uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
      id               uuid NOT NULL DEFAULT gen_random_uuid(),
      key_ref          text NOT NULL CHECK (key_ref ~ '^[0-9a-f]{24}$'),
      key_alias        text,
      model            text NOT NULL CHECK (length(model) BETWEEN 1 AND 120),
      status           text NOT NULL CHECK (status IN ('queued', 'running', 'requires_action', 'completed',
                                                         'failed', 'cancelled')),
      input            jsonb NOT NULL,
      output           jsonb,
      required_action  jsonb,
      error_code       text,
      created_at       timestamptz NOT NULL DEFAULT now(),
      updated_at       timestamptz NOT NULL DEFAULT now(),
      PRIMARY KEY (tenant_id, id)
    )""")
    op.execute("CREATE INDEX api_runs_created ON api_runs (created_at)")
    op.execute("CREATE INDEX api_runs_status ON api_runs (status) WHERE status IN ('queued', 'running')")
    op.execute("REVOKE ALL ON api_runs FROM hisar_ro")
    op.execute("ALTER TABLE api_runs ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE api_runs FORCE ROW LEVEL SECURITY")
    op.execute(f"""CREATE POLICY api_runs_tenant ON api_runs
                   USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")
    op.execute("ALTER TABLE generated_files ADD COLUMN run_id uuid")
    op.execute("ALTER TABLE assistant_embeds ADD COLUMN write_enabled boolean NOT NULL DEFAULT false")


def downgrade() -> None:
    op.execute("ALTER TABLE assistant_embeds DROP COLUMN write_enabled")
    op.execute("ALTER TABLE generated_files DROP COLUMN run_id")
    op.execute("DROP TABLE api_runs")
