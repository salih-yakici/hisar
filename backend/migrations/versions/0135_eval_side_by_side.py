"""evaluation: yan yana karşılaştırmanın taban kolu (IAK Aşama 2, ADR-024 eki 2)

`eval_runs.base_for_run_id`: yalnızca taban kolun satırında dolu, formdaki ayarla koşan kolu gösterir. Bileşik FK başka
kurumun koşusunu göstermeyi engeller (FK denetimi RLS'i atlar); aynı asistana ait olmayı servis denetler. Silme
davranışı NO ACTION: asistan ve kurum silinince iki satır aynı komutla gider. Kısmi tekil indeks: bir kolun en çok bir
tabanı olur; koşu silinirken bu sütun aranır.

Yalnızca sütun ekler, var olan satırlar NULL kalır; RLS, FORCE ve yetkiler tablodan gelir. Geri alma sütunu düşürür:
taban kolun satırı olağan bir koşu gibi görünür, veri silinmez.

Revision ID: 0135
Revises: 0134
"""
from alembic import op

revision = "0135"
down_revision = "0134"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    ALTER TABLE eval_runs
      ADD COLUMN base_for_run_id uuid CHECK (base_for_run_id <> id),
      ADD CONSTRAINT eval_runs_base_for_fkey FOREIGN KEY (tenant_id, base_for_run_id)
        REFERENCES eval_runs (tenant_id, id)""")
    op.execute("CREATE UNIQUE INDEX eval_runs_base_for ON eval_runs (tenant_id, base_for_run_id) "
               "WHERE base_for_run_id IS NOT NULL")


def downgrade() -> None:
    op.execute("ALTER TABLE eval_runs DROP COLUMN base_for_run_id")
