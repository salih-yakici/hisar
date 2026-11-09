"""Sesli görüşme kaydı (SES S6, ADR-089): yalnızca üst veri

Revision ID: 0091
Revises: 0090

voice_calls: asistan, kişi (portal kullanıcısının kimliği), süre, tur sayısı, STT / LLM / TTS ortalama ve en yüksek
gecikme (ms), bitiş nedeni (client_left · silence · max_duration), hata kodları. Konuşma metni ve ses tutulmaz.
voice-agent görüşme bitince voice-service'in iç ucuna yazar (kişinin anahtarıyla; kurum anahtardan).
RLS + FORCE, hisar_ro kapalı (kişi kimliği).
"""
from alembic import op

revision = "0091"
down_revision = "0090"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("""
    CREATE TABLE voice_calls (
      tenant_id    uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
      id           uuid NOT NULL DEFAULT gen_random_uuid(),
      assistant    text NOT NULL CHECK (length(assistant) BETWEEN 1 AND 80),
      actor        text NOT NULL,
      duration_s   real NOT NULL CHECK (duration_s >= 0),
      turns        integer NOT NULL CHECK (turns >= 0),
      stt_avg_ms   integer, stt_max_ms integer,
      llm_avg_ms   integer, llm_max_ms integer,
      tts_avg_ms   integer, tts_max_ms integer,
      end_reason   text NOT NULL CHECK (end_reason IN ('client_left', 'silence', 'max_duration', 'error')),
      errors       text[] NOT NULL DEFAULT '{}',
      created_at   timestamptz NOT NULL DEFAULT now(),
      PRIMARY KEY (tenant_id, id)
    )""")
    op.execute("CREATE INDEX voice_calls_recent ON voice_calls (tenant_id, created_at DESC)")
    op.execute("REVOKE ALL ON voice_calls FROM hisar_ro")
    op.execute("ALTER TABLE voice_calls ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE voice_calls FORCE ROW LEVEL SECURITY")
    op.execute(f"""CREATE POLICY voice_calls_tenant ON voice_calls
                   USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")


def downgrade() -> None:
    op.execute("DROP TABLE voice_calls")
