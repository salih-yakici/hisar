"""Toplu transkripsiyon ve analiz (SES S5, ADR-088 eki)

Revision ID: 0088
Revises: 0087

voice_batches: kurumun toplu işi. Durum: draft → (waiting_window →) queued → running → done | failed; canceled.
  `key_sealed` işin çağrı anahtarı (SecretBox, bağlam = iş kimliği; ADR-048 deseni) — DBOS'ta yalnızca kimlik.
  `questions` kurumun her kayıt için sorduğu sorular; `not_before` gece penceresinin başı.
voice_batch_items: kayıt. Ses ve transkript kurumun `voice` kovasında (anahtarları burada); analiz (özet, duygu,
  konular, cevaplar) satırda. Saklama `voice_batch_retention_days` (voice-worker siler).
RLS + FORCE, hisar_ro kapalı (görüşme içeriği).
"""
from alembic import op

revision = "0088"
down_revision = "0087"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("""
    CREATE TABLE voice_batches (
      tenant_id    uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
      id           uuid NOT NULL DEFAULT gen_random_uuid(),
      name         text NOT NULL CHECK (length(name) BETWEEN 1 AND 80),
      channel      text NOT NULL CHECK (channel IN ('api', 'portal')),
      status       text NOT NULL DEFAULT 'draft' CHECK (status IN
                     ('draft', 'waiting_window', 'queued', 'running', 'done', 'failed', 'canceled')),
      language     text,
      questions    text[] NOT NULL DEFAULT '{}',
      night        boolean NOT NULL DEFAULT false,
      key_sealed   text,
      created_by   text NOT NULL,
      error_code   text,
      created_at   timestamptz NOT NULL DEFAULT now(),
      started_at   timestamptz,
      finished_at  timestamptz,
      not_before   timestamptz,
      PRIMARY KEY (tenant_id, id)
    )""")
    op.execute("CREATE INDEX voice_batches_recent ON voice_batches (tenant_id, created_at DESC)")
    op.execute("""
    CREATE TABLE voice_batch_items (
      tenant_id       uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
      id              uuid NOT NULL DEFAULT gen_random_uuid(),
      batch_id        uuid NOT NULL,
      position        integer NOT NULL,
      filename        text NOT NULL CHECK (length(filename) BETWEEN 1 AND 200),
      content_type    text NOT NULL,
      size            integer NOT NULL CHECK (size > 0),
      audio_key       text,
      transcript_key  text,
      status          text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'done', 'failed', 'canceled')),
      error_code      text,
      duration_s      real,
      summary         text,
      sentiment       text CHECK (sentiment IN ('olumlu', 'notr', 'olumsuz')),
      topics          text[] NOT NULL DEFAULT '{}',
      answers         jsonb NOT NULL DEFAULT '[]',
      truncated       boolean NOT NULL DEFAULT false,
      processed_at    timestamptz,
      PRIMARY KEY (tenant_id, id),
      UNIQUE (tenant_id, batch_id, position),
      FOREIGN KEY (tenant_id, batch_id) REFERENCES voice_batches (tenant_id, id) ON DELETE CASCADE
    )""")
    for table in ("voice_batches", "voice_batch_items"):
        op.execute(f"REVOKE ALL ON {table} FROM hisar_ro")
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute(f"""CREATE POLICY {table}_tenant ON {table}
                       USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")


def downgrade() -> None:
    op.execute("DROP TABLE voice_batch_items")
    op.execute("DROP TABLE voice_batches")
