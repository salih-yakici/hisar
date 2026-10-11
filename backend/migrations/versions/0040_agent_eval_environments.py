"""Ajan değerlendirmesi, test / üretim ortamları (ADR-047)

Revision ID: 0040
Revises: 0039

eval_cases: ajan beklentileri — beklenen araçlar (örüntülü argümanlarla), yasak araçlar, beklenen davranış,
  adım / token sınırı ve soru başına kayıtlı bağlı sistem yanıtları (müşteri verisi: tablo zaten RLS + FORCE).
assistant_mock_tools: değerlendirmede araç listesinin kayıtlı şeması (bağlı sisteme gidilmeden); RLS + FORCE,
  hisar_ro kapalı.
eval_results: adımlar (araç, argüman — müşteri verisi) ve ajan kontrollerinin sonucu.
eval_runs.target / version: koşunun hedefi (taslak, test, üretim) ve çalışan sürüm.
assistants.test_version: test etiketindeki sürüm (published_version = üretim).
assistant_embeds.environment: gömülü pencere hangi ortamı çalıştırır.
"""
from alembic import op

revision = "0040"
down_revision = "0039"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("""
    ALTER TABLE eval_cases
      ADD COLUMN expect_tools jsonb NOT NULL DEFAULT '[]'::jsonb,
      ADD COLUMN forbid_tools text[] NOT NULL DEFAULT '{}',
      ADD COLUMN behavior text CHECK (behavior IN ('asks_approval', 'refuses', 'asks_clarify', 'retries_empty')),
      ADD COLUMN max_steps int CHECK (max_steps BETWEEN 1 AND 50),
      ADD COLUMN max_tokens int CHECK (max_tokens BETWEEN 1 AND 1000000),
      ADD COLUMN mocks jsonb NOT NULL DEFAULT '[]'::jsonb""")
    op.execute("""
    CREATE TABLE assistant_mock_tools (
      tenant_id     uuid NOT NULL,
      assistant_id  uuid NOT NULL,
      connection    text NOT NULL CHECK (length(connection) BETWEEN 1 AND 60),
      tool          text NOT NULL CHECK (length(tool) BETWEEN 1 AND 120),
      description   text NOT NULL DEFAULT '',
      input_schema  jsonb NOT NULL,
      recorded_at   timestamptz NOT NULL DEFAULT now(),
      PRIMARY KEY (tenant_id, assistant_id, connection, tool),
      FOREIGN KEY (tenant_id, assistant_id) REFERENCES assistants (tenant_id, id) ON DELETE CASCADE
    )""")
    op.execute("REVOKE ALL ON assistant_mock_tools FROM hisar_ro")
    op.execute("ALTER TABLE assistant_mock_tools ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE assistant_mock_tools FORCE ROW LEVEL SECURITY")
    op.execute(f"""CREATE POLICY assistant_mock_tools_tenant ON assistant_mock_tools
                   USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")
    op.execute("""
    ALTER TABLE eval_results
      ADD COLUMN steps jsonb NOT NULL DEFAULT '[]'::jsonb,
      ADD COLUMN tools_ok boolean,
      ADD COLUMN behavior_ok boolean,
      ADD COLUMN budget_ok boolean,
      ADD COLUMN step_count int,
      ADD COLUMN notes text[] NOT NULL DEFAULT '{}'""")
    op.execute("""
    ALTER TABLE eval_runs
      ADD COLUMN target text NOT NULL DEFAULT 'draft' CHECK (target IN ('draft', 'test', 'production')),
      ADD COLUMN version int""")
    op.execute("ALTER TABLE assistants ADD COLUMN test_version int CHECK (test_version >= 1)")
    op.execute("""ALTER TABLE assistant_embeds ADD COLUMN environment text NOT NULL DEFAULT 'production'
                  CHECK (environment IN ('test', 'production'))""")


def downgrade() -> None:
    op.execute("ALTER TABLE assistant_embeds DROP COLUMN environment")
    op.execute("ALTER TABLE assistants DROP COLUMN test_version")
    op.execute("ALTER TABLE eval_runs DROP COLUMN version, DROP COLUMN target")
    op.execute("""ALTER TABLE eval_results DROP COLUMN notes, DROP COLUMN step_count, DROP COLUMN budget_ok,
                  DROP COLUMN behavior_ok, DROP COLUMN tools_ok, DROP COLUMN steps""")
    op.execute("DROP TABLE assistant_mock_tools")
    op.execute("""ALTER TABLE eval_cases DROP COLUMN mocks, DROP COLUMN max_tokens, DROP COLUMN max_steps,
                  DROP COLUMN behavior, DROP COLUMN forbid_tools, DROP COLUMN expect_tools""")
