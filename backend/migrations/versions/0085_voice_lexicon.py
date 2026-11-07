"""Ses sözlüğü (SES S3, ADR-088): kurumun telaffuz kayıtları ve tanınacak kelimeleri

Revision ID: 0085
Revises: 0084

voice_lexicon_entries (voice modülünün ilk tablosu):
  kind = 'tts' → yazılış (term) seslendirmede okunuşa (reading) çevrilir: "Maxi" → "maksi", "TL" → "Türk lirası";
  kind = 'stt' → tanınması zor kelime; yazıya dökmede Whisper'ın ipucu metnine eklenir (okunuş yok).
  Kurum içinde tür + yazılış tekil (büyük / küçük harf duyarsız). RLS + FORCE, hisar_ro kapalı.
"""
from alembic import op

revision = "0085"
down_revision = "0084"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("""
    CREATE TABLE voice_lexicon_entries (
      tenant_id       uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
      id              uuid NOT NULL DEFAULT gen_random_uuid(),
      kind            text NOT NULL CHECK (kind IN ('tts', 'stt')),
      term            text NOT NULL CHECK (length(term) BETWEEN 1 AND 80),
      reading         text CHECK (length(reading) BETWEEN 1 AND 200),
      case_sensitive  boolean NOT NULL DEFAULT false,
      note            text CHECK (length(note) <= 200),
      created_by      text,
      created_at      timestamptz NOT NULL DEFAULT now(),
      updated_at      timestamptz NOT NULL DEFAULT now(),
      PRIMARY KEY (tenant_id, id),
      CHECK ((kind = 'tts') = (reading IS NOT NULL))
    )""")
    op.execute("CREATE UNIQUE INDEX voice_lexicon_entries_term ON voice_lexicon_entries (tenant_id, kind, lower(term))")
    op.execute("REVOKE ALL ON voice_lexicon_entries FROM hisar_ro")
    op.execute("ALTER TABLE voice_lexicon_entries ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE voice_lexicon_entries FORCE ROW LEVEL SECURITY")
    op.execute(f"""CREATE POLICY voice_lexicon_entries_tenant ON voice_lexicon_entries
                   USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")


def downgrade() -> None:
    op.execute("DROP TABLE voice_lexicon_entries")
