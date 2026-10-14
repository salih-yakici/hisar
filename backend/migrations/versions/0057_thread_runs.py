"""Thread'de koşu (H20 adım 8a, Agent Protocol): thread başına tek süren koşu, thread koşu listesi, son kullanıcı

Revision ID: 0057
Revises: 0056

- `runs_thread_running`: bir thread'de aynı anda tek `running` koşu (istek sürecindeki koşu ile işçi aynı thread'de
  yarışırsa ikincisi DB'de durur; `multitask_strategy` buna göre `reject` ya da `enqueue`).
- `runs_thread_list`: thread'in koşuları, yeniden eskiye.
- `end_user`: son kullanıcı (H20 adım 8d; Agent Protocol `metadata.user_id`, OpenAI `user`). Plan bu sütunu adım 7'ye
  (0055) yazmıştı, orada eksik kalmıştı. Biçim kimlik, içerik değil; `hisar_ro` sütun yetkisi 0055 listesiyle sınırlı.
"""
from alembic import op

revision = "0057"
down_revision = "0056"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE runs ADD COLUMN end_user text CHECK (end_user ~ '^[A-Za-z0-9._:-]{1,64}$')")
    op.execute("CREATE UNIQUE INDEX runs_thread_running ON runs (tenant_id, thread_id) "
               "WHERE status = 'running' AND thread_id IS NOT NULL")
    op.execute("CREATE INDEX runs_thread_list ON runs (tenant_id, thread_id, created_at DESC) "
               "WHERE thread_id IS NOT NULL")


def downgrade() -> None:
    op.execute("DROP INDEX runs_thread_list")
    op.execute("DROP INDEX runs_thread_running")
    op.execute("ALTER TABLE runs DROP COLUMN end_user")
