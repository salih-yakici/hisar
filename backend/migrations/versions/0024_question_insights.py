"""Soru konuları (ADR-033): kurum açar, maskeli sorular kısa süre, yalnızca k-anonim konular görünür

Revision ID: 0024
Revises: 0023

question_insights: kurum ayarı (varsayılan kapalı; sahibi açar). salt: kişi anahtarı için kurum başına rastgele
  tuz — yalnızca farklı kişi sayımı içindir (kimin sorduğu gösterilmez).
assistant_questions: portal sorusu, koruma desenleriyle MASKELENMİŞ (≤ 1000 kr), kişi anahtarı (tuzlu özet),
  cevapsız mı, gömme vektörü (gruplama için). Saklama kısa (QUESTION_RETENTION_DAYS, 30); ayar kapanınca hemen silinir.
question_topics: gece işinin ürettiği konular — yalnızca en az k farklı kişinin sorduğu konular yazılır.
Hepsi RLS + FORCE; soru metni hisar_ro'ya kapalı; içerik loglanmaz.
"""
from alembic import op

revision = "0024"
down_revision = "0023"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("""
    CREATE TABLE question_insights (
      tenant_id   uuid PRIMARY KEY REFERENCES tenants(id) ON DELETE CASCADE,
      enabled     boolean NOT NULL DEFAULT false,
      salt        text NOT NULL CHECK (salt ~ '^[0-9a-f]{32,}$'),   -- uygulama üretir (secrets)
      changed_by  text,
      changed_at  timestamptz NOT NULL DEFAULT now()
    )""")
    op.execute("""
    CREATE TABLE assistant_questions (
      tenant_id       uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
      id              uuid NOT NULL DEFAULT gen_random_uuid(),
      assistant_slug  text NOT NULL CHECK (length(assistant_slug) BETWEEN 1 AND 80),
      person          text NOT NULL CHECK (person ~ '^[0-9a-f]{64}$'),
      question        text NOT NULL CHECK (length(question) BETWEEN 1 AND 1000),
      not_found       boolean NOT NULL DEFAULT false,
      embedding       vector(1024),
      created_at      timestamptz NOT NULL DEFAULT now(),
      PRIMARY KEY (tenant_id, id)
    )""")
    op.execute("CREATE INDEX assistant_questions_recent ON assistant_questions (tenant_id, assistant_slug, created_at)")
    op.execute("""
    CREATE TABLE question_topics (
      tenant_id       uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
      assistant_slug  text NOT NULL,
      rank            integer NOT NULL CHECK (rank >= 0),
      label           text NOT NULL CHECK (length(label) BETWEEN 1 AND 200),
      questions       integer NOT NULL,
      people          integer NOT NULL,
      not_found       integer NOT NULL,
      computed_at     timestamptz NOT NULL DEFAULT now(),
      PRIMARY KEY (tenant_id, assistant_slug, rank)
    )""")
    for table in ("question_insights", "assistant_questions", "question_topics"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(f"""CREATE POLICY {table}_tenant ON {table}
                       USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")
    op.execute("REVOKE ALL ON assistant_questions FROM hisar_ro")
    op.execute("REVOKE ALL ON question_insights FROM hisar_ro")


def downgrade() -> None:
    op.execute("DROP TABLE question_topics")
    op.execute("DROP TABLE assistant_questions")
    op.execute("DROP TABLE question_insights")
