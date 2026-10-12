"""Asistan koşu özeti (ADR-031): asistan sağlığı ve kategorili hata, İÇERİKSİZ

Revision ID: 0020
Revises: 0019

assistant_runs: asistan çağrısı başına bir satır — süre, sonuç (answered / not_found / error), hata kodu ve
kategorisi, koruma kuralının etiketi (TCKN, IBAN… ya da "word"; kelime asla), araç adımlarının adı + sonucu,
istek kimliği (kullanıcının gördüğü referans kodu). Soru, cevap, araç girdisi/çıktısı ve kullanıcı kimliği YOK
(ANAYASA §7.7, KVKK: kurum yöneticisi çalışanın ne sorduğunu buradan göremez).
- RLS + FORCE; agent-service (hisar_app) yazar, portal (hisar_app) kendi kurumununkini okur.
- Saklama: ingest-worker süpürücüsü kurum kurum (RLS bağlamında) eskiyenleri siler
  (ASSISTANT_RUN_RETENTION_DAYS, varsayılan 90 gün). Satırlar değiştirilmez (UPDATE yok).
"""
from alembic import op

revision = "0020"
down_revision = "0019"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("""
    CREATE TABLE assistant_runs (
      tenant_id          uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
      id                 uuid NOT NULL,
      assistant_slug     text NOT NULL CHECK (length(assistant_slug) BETWEEN 1 AND 80),
      channel            text NOT NULL CHECK (channel IN ('portal', 'api', 'embed', 'eval')),
      started_at         timestamptz NOT NULL,
      duration_ms        integer NOT NULL CHECK (duration_ms >= 0),
      outcome            text NOT NULL CHECK (outcome IN ('answered', 'not_found', 'error')),
      error_code         text CHECK (length(error_code) <= 60),
      error_category     text CHECK (error_category IN ('limit', 'guard', 'context', 'timeout', 'model', 'search',
                                                        'internal')),
      guard_rule         text CHECK (guard_rule ~ '^[A-Za-z0-9_]{1,24}$'),
      tool_calls         jsonb NOT NULL DEFAULT '[]',
      request_id         text CHECK (request_id ~ '^[0-9a-f]{32}$'),
      prompt_tokens      integer NOT NULL DEFAULT 0,
      completion_tokens  integer NOT NULL DEFAULT 0,
      PRIMARY KEY (tenant_id, id),
      CHECK ((outcome = 'error') = (error_code IS NOT NULL))
    )""")
    op.execute("CREATE INDEX assistant_runs_recent ON assistant_runs (tenant_id, started_at DESC)")
    op.execute("ALTER TABLE assistant_runs ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE assistant_runs FORCE ROW LEVEL SECURITY")
    op.execute(f"""CREATE POLICY assistant_runs_tenant ON assistant_runs
                   USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")
    op.execute("REVOKE UPDATE ON assistant_runs FROM hisar_app")
    op.execute("GRANT SELECT ON assistant_runs TO hisar_ro")


def downgrade() -> None:
    op.execute("DROP TABLE assistant_runs")
