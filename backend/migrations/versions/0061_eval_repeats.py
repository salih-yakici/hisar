"""Değerlendirmede tekrar ve güvenilirlik sorunları (DG): set N kez koşar, soru başına başarı oranı ve kararsızlık

Revision ID: 0061
Revises: 0060

`eval_runs.repeats` (1–10; kurumun üst sınırı `eval_repeats_max`), sonuç satırı soru × deneme (`attempt`). `problems`:
ajan katmanının o denemede yakaladığı sorunlar (boş cevap, sahte onay, ilan edip yapmama…) — içerik değil, neden adı.
"""
from alembic import op

revision = "0061"
down_revision = "0060"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE eval_runs ADD COLUMN repeats int NOT NULL DEFAULT 1 CHECK (repeats BETWEEN 1 AND 10)")
    op.execute("ALTER TABLE eval_results ADD COLUMN attempt int NOT NULL DEFAULT 0 CHECK (attempt >= 0)")
    op.execute("ALTER TABLE eval_results ADD COLUMN problems text[] NOT NULL DEFAULT '{}'")
    op.execute("ALTER TABLE eval_results DROP CONSTRAINT eval_results_pkey")
    op.execute("ALTER TABLE eval_results ADD PRIMARY KEY (tenant_id, run_id, position, attempt)")


def downgrade() -> None:
    op.execute("DELETE FROM eval_results WHERE attempt > 0")
    op.execute("ALTER TABLE eval_results DROP CONSTRAINT eval_results_pkey")
    op.execute("ALTER TABLE eval_results ADD PRIMARY KEY (tenant_id, run_id, position)")
    op.execute("ALTER TABLE eval_results DROP COLUMN problems")
    op.execute("ALTER TABLE eval_results DROP COLUMN attempt")
    op.execute("ALTER TABLE eval_runs DROP COLUMN repeats")
