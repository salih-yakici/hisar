"""Sesli görüşmenin metni ve analizi (SES S6b, ADR-089 ek 3): denetim izi

Revision ID: 0092
Revises: 0091

voice_call_turns: görüşmenin turları — sıra, rol (user · assistant), metin, görüşme başından ms, araya girildi mi.
Her görüşmede saklanır (TL kararı: denetim izi); ses saklanmaz. Saklama `voice_call_retention_days`: süre dolunca
turlar ve analiz silinir (`transcript_purged_at`), içeriksiz üst veri kalır.

voice_calls'a: konuşma ölçüleri (kullanıcının ve asistanın konuşma süresi, araya girme, kullanıcı susunca ilk sese
gecikme ortalama / p95), görüşme analizi (durum, özet, duygu, konular, çağrı nedeni, kontrol listesi sonucu, kalite
puanı, hata kodu) ve analiz anahtarı (görüşmenin çağrı anahtarı, SecretBox ile; analizden sonra silinir).
RLS + FORCE, hisar_ro kapalı (konuşma metni).
"""
from alembic import op

revision = "0092"
down_revision = "0091"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("""
    ALTER TABLE voice_calls
      ADD COLUMN user_talk_s      real CHECK (user_talk_s >= 0),
      ADD COLUMN bot_talk_s       real CHECK (bot_talk_s >= 0),
      ADD COLUMN interruptions    integer NOT NULL DEFAULT 0 CHECK (interruptions >= 0),
      ADD COLUMN latency_avg_ms   integer,
      ADD COLUMN latency_p95_ms   integer,
      ADD COLUMN analysis_status  text NOT NULL DEFAULT 'none'
                 CHECK (analysis_status IN ('none', 'pending', 'done', 'failed', 'skipped')),
      ADD COLUMN analysis_error   text,
      ADD COLUMN summary          text,
      ADD COLUMN sentiment        text CHECK (sentiment IN ('olumlu', 'notr', 'olumsuz')),
      ADD COLUMN topics           text[] NOT NULL DEFAULT '{}',
      ADD COLUMN reason           text,
      ADD COLUMN checklist        jsonb,
      ADD COLUMN quality_score    real CHECK (quality_score BETWEEN 0 AND 1),
      ADD COLUMN key_sealed       text,
      ADD COLUMN transcript_purged_at timestamptz
    """)
    op.execute("""
    CREATE TABLE voice_call_turns (
      tenant_id    uuid NOT NULL,
      call_id      uuid NOT NULL,
      seq          integer NOT NULL CHECK (seq >= 0),
      role         text NOT NULL CHECK (role IN ('user', 'assistant')),
      text         text NOT NULL,
      at_ms        integer NOT NULL CHECK (at_ms >= 0),
      interrupted  boolean NOT NULL DEFAULT false,
      PRIMARY KEY (tenant_id, call_id, seq),
      FOREIGN KEY (tenant_id, call_id) REFERENCES voice_calls (tenant_id, id) ON DELETE CASCADE
    )""")
    op.execute("REVOKE ALL ON voice_call_turns FROM hisar_ro")
    op.execute("ALTER TABLE voice_call_turns ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE voice_call_turns FORCE ROW LEVEL SECURITY")
    op.execute(f"""CREATE POLICY voice_call_turns_tenant ON voice_call_turns
                   USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")
    op.execute("CREATE INDEX voice_calls_assistant ON voice_calls (tenant_id, assistant, created_at DESC)")


def downgrade() -> None:
    op.execute("DROP INDEX voice_calls_assistant")
    op.execute("DROP TABLE voice_call_turns")
    op.execute("""
    ALTER TABLE voice_calls
      DROP COLUMN user_talk_s, DROP COLUMN bot_talk_s, DROP COLUMN interruptions, DROP COLUMN latency_avg_ms,
      DROP COLUMN latency_p95_ms, DROP COLUMN analysis_status, DROP COLUMN analysis_error, DROP COLUMN summary,
      DROP COLUMN sentiment, DROP COLUMN topics, DROP COLUMN reason, DROP COLUMN checklist, DROP COLUMN quality_score,
      DROP COLUMN key_sealed, DROP COLUMN transcript_purged_at
    """)
