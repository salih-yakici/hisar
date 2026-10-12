"""Asistan değerlendirmesi (ADR-024): altın set, koşular, sonuçlar

Revision ID: 0015
Revises: 0014

- eval_cases: asistan başına müşterinin altın seti (soru, beklenen cevap, olmazsa olmaz ifadeler, kaynak,
  "cevabı yok" işareti). Asistan silinince düşer.
- eval_runs: koşu (kuyrukta / çalışıyor / bitti / hata / iptal), başlatıldığı andaki setin kopyası,
  kaydedilmemiş taslak değerlendirmesi için
  taslak tanımı, başlatanın yetki anlık görüntüsü (işçi aynı gruplarla çağırır).
- eval_results: soru başına sonuç; vaka sonradan silinse de soru/beklenen anlık görüntü olarak kalır.
- Hepsi kiracı RLS'i + bileşik FK (başka kiracının asistanına/koşusuna satır yazılamaz). Müşteri verisi:
  loglanmaz (ANAYASA §7.7), kiracı silinince düşer.
"""
from alembic import op

revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"


def _rls(table: str) -> None:
    op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
    op.execute(f"""
    CREATE POLICY {table}_tenant ON {table}
      USING      (tenant_id = {_CURRENT_TENANT})
      WITH CHECK (tenant_id = {_CURRENT_TENANT})""")


def upgrade() -> None:
    op.execute("""
    CREATE TABLE eval_cases (
      id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      tenant_id     uuid NOT NULL,
      assistant_id  uuid NOT NULL,
      position      int  NOT NULL,
      question      text NOT NULL CHECK (char_length(question) BETWEEN 1 AND 2000),
      expected      text NOT NULL DEFAULT '' CHECK (char_length(expected) <= 4000),
      must_include  text[] NOT NULL DEFAULT '{}' CHECK (cardinality(must_include) <= 10),
      source        text CHECK (char_length(source) <= 200),
      refuse        boolean NOT NULL DEFAULT false,
      tag           text CHECK (char_length(tag) <= 40),
      created_at    timestamptz NOT NULL DEFAULT now(),
      updated_at    timestamptz NOT NULL DEFAULT now(),
      UNIQUE (tenant_id, id),
      CONSTRAINT eval_cases_assistant_fkey FOREIGN KEY (tenant_id, assistant_id)
        REFERENCES assistants (tenant_id, id) ON DELETE CASCADE
    )""")
    op.execute("CREATE INDEX eval_cases_assistant ON eval_cases (tenant_id, assistant_id, position)")
    _rls("eval_cases")

    op.execute("""
    CREATE TABLE eval_runs (
      id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
      tenant_id     uuid NOT NULL,
      assistant_id  uuid NOT NULL,
      status        text NOT NULL DEFAULT 'queued'
                    CHECK (status IN ('queued', 'running', 'done', 'failed', 'cancelled')),
      draft         jsonb,
      cases         jsonb NOT NULL,          -- başlatıldığı andaki altın set (kuyruktayken set düzenlenebilir)
      actor         jsonb NOT NULL,
      total         int  NOT NULL CHECK (total >= 0),
      done          int  NOT NULL DEFAULT 0,
      passed        int  NOT NULL DEFAULT 0,
      partial       int  NOT NULL DEFAULT 0,
      failed        int  NOT NULL DEFAULT 0,
      error         text,
      created_at    timestamptz NOT NULL DEFAULT now(),
      started_at    timestamptz,
      finished_at   timestamptz,
      UNIQUE (tenant_id, id),
      CONSTRAINT eval_runs_assistant_fkey FOREIGN KEY (tenant_id, assistant_id)
        REFERENCES assistants (tenant_id, id) ON DELETE CASCADE
    )""")
    op.execute("CREATE INDEX eval_runs_assistant ON eval_runs (tenant_id, assistant_id, created_at DESC)")
    _rls("eval_runs")

    op.execute("""
    CREATE TABLE eval_results (
      tenant_id        uuid NOT NULL,
      run_id           uuid NOT NULL,
      position         int  NOT NULL,
      case_id          uuid,
      question         text NOT NULL,
      expected         text NOT NULL,
      refuse           boolean NOT NULL,
      answer           text NOT NULL,
      verdict          text NOT NULL CHECK (verdict IN ('correct', 'partial', 'incorrect', 'error')),
      reason           text NOT NULL DEFAULT '',
      must_include_ok  boolean,
      source_ok        boolean,
      refuse_ok        boolean,
      passed           boolean NOT NULL,
      sources          jsonb NOT NULL DEFAULT '[]',
      duration_ms      int,
      tokens           int,
      PRIMARY KEY (tenant_id, run_id, position),
      CONSTRAINT eval_results_run_fkey FOREIGN KEY (tenant_id, run_id)
        REFERENCES eval_runs (tenant_id, id) ON DELETE CASCADE
    )""")
    _rls("eval_results")


def downgrade() -> None:
    op.execute("DROP TABLE eval_results")
    op.execute("DROP TABLE eval_runs")
    op.execute("DROP TABLE eval_cases")
