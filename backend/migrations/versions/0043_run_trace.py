"""Koşu izi (ADR-050): asistan koşusunun içeriksiz zaman çizelgesi

Revision ID: 0043
Revises: 0042

assistant_runs'a:
- model_role (strong / medium…; ad değil, ANAYASA §7.5), turns (model çağrısı sayısı), retries (boş / geçersiz cevapta
  yeniden deneme), fallback_used (yedek model denendi mi), finish (answered / not_found / empty / turn_limit /
  approval / error),
- timeline jsonb: [{k: model|tool|retry|fallback, ms, tokens?, tool?, ok?, error?, count?, reason?}] — araç adı,
  süre, sonuç ve kayıt sayısı; soru, cevap, araç girdisi / çıktısı YOK (ANAYASA §7.7, ADR-031),
- api_run_id: çalıştırma API'sinden geldiyse çalıştırma kimliği (/v1/runs, ADR-046).
Satırlar yine değiştirilmez; saklama ADR-031 süpürücüsüyle.
"""
from alembic import op

revision = "0043"
down_revision = "0042"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    ALTER TABLE assistant_runs
      ADD COLUMN model_role    text CHECK (model_role ~ '^[a-z]{1,16}$'),
      ADD COLUMN turns         integer NOT NULL DEFAULT 0 CHECK (turns >= 0),
      ADD COLUMN retries       integer NOT NULL DEFAULT 0 CHECK (retries >= 0),
      ADD COLUMN fallback_used boolean NOT NULL DEFAULT false,
      ADD COLUMN finish        text CHECK (finish IN ('answered', 'not_found', 'empty', 'turn_limit', 'approval',
                                                     'error')),
      ADD COLUMN timeline      jsonb NOT NULL DEFAULT '[]' CHECK (jsonb_typeof(timeline) = 'array'
                                                                  AND jsonb_array_length(timeline) <= 200),
      ADD COLUMN api_run_id    uuid""")
    op.execute("CREATE INDEX assistant_runs_slug ON assistant_runs (tenant_id, assistant_slug, started_at DESC)")


def downgrade() -> None:
    op.execute("DROP INDEX assistant_runs_slug")
    op.execute("""
    ALTER TABLE assistant_runs DROP COLUMN model_role, DROP COLUMN turns, DROP COLUMN retries,
      DROP COLUMN fallback_used, DROP COLUMN finish, DROP COLUMN timeline, DROP COLUMN api_run_id""")
