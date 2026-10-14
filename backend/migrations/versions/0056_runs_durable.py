"""Arka plan koşusu DBOS'ta (H20 adım 7b, §15.13): kuyruktaki koşunun yürütme verisi `runs` satırında

Revision ID: 0056
Revises: 0055

DBOS'ta yalnızca koşu kimliği durur (§2); işçinin koşuyu kurmak için gerektirdiği veri satırdadır ve yalnızca koşu
kuyrukta ya da sürerken tutulur:
- `key_sealed`: müşteri anahtarı, şifreli (SecretBox, bağlam = koşu kimliği); işçi çağıranı LiteLLM'den yeniden kurar.
- `input_files`: satır içi dosyalar (ad → base64), ilk çalıştırma için.
- `command`: onay kararıyla devam (`{"action": {"id", "decision"}}`).

Koşu pending / running dışına çıkınca üçü de boşalır (CHECK; tetikleyici bitmiş koşuyu zaten kilitler). `hisar_ro`
sütun yetkisi 0055'teki özet sütunlarıyla sınırlı: yeni sütunlar ona kapalı.
"""
from alembic import op

revision = "0056"
down_revision = "0055"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
    ALTER TABLE runs
      ADD COLUMN key_sealed  text,
      ADD COLUMN input_files jsonb,
      ADD COLUMN command     jsonb,
      ADD CONSTRAINT runs_exec_only_active CHECK (
        status IN ('pending', 'running') OR (key_sealed IS NULL AND input_files IS NULL AND command IS NULL))""")


def downgrade() -> None:
    op.execute("ALTER TABLE runs DROP CONSTRAINT runs_exec_only_active, DROP COLUMN command, "
               "DROP COLUMN input_files, DROP COLUMN key_sealed")
