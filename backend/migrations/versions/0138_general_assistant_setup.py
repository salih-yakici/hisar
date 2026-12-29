"""studio: genel asistanın adı, simgesi ve kurulum durumu (IKK, ADR-037 eki)

- `name`, `avatar`: kurumun verdiği ad ve hazır simge; boş → "Genel asistan" ve varsayılan simge.
- `setup_state`: `pending` kurum kurulumu bitirmedi (satırı olmayan kurum da), `reminder` eski kurum yalnız hatırlatma
  görür, `done` bitti.

Var olan kurum (`active`, `suspended`) kilitlenmez: talimatı boş ya da 0137'nin metniyle birebir aynıysa `reminder`,
değilse `done`; satırı olmayana hazır metinle `reminder` satırı açılır. Onay bekleyen ya da kurulan kurum `pending`
kalır. Kurum durumu RLS'siz `tenant_directory`'den; metin, `changed_by` ve `changed_at` değişmez.
Geri alma sütunları kaldırır; açılan satırlar varsayılanla aynı olduğundan kalır.

Revision ID: 0138
Revises: 0137
"""
from alembic import op
from sqlalchemy import text

revision = "0138"
down_revision = "0137"
branch_labels = None
depends_on = None

_DEFAULT = "Kullanıcının dilinde, kısa ve net cevap ver. Bilmediğin bilgiyi uydurma; emin olmadığın yerde bunu söyle."
_EXISTING = "SELECT tenant_id FROM tenant_directory WHERE status IN ('active', 'suspended')"


def upgrade() -> None:
    op.execute("""
    ALTER TABLE tenant_general_assistant
      ADD COLUMN name text CHECK (char_length(name) BETWEEN 1 AND 40),
      ADD COLUMN avatar text CHECK (avatar ~ '^preset:[a-z0-9-]{1,40}$'),
      ADD COLUMN setup_state text NOT NULL DEFAULT 'pending' CHECK (setup_state IN ('pending', 'reminder', 'done'))""")
    op.execute("ALTER TABLE tenant_general_assistant NO FORCE ROW LEVEL SECURITY")      # bütün kurumlarda
    op.execute(text(f"""
        UPDATE tenant_general_assistant
           SET setup_state = CASE WHEN instructions IN ('', :text) THEN 'reminder' ELSE 'done' END
         WHERE tenant_id IN ({_EXISTING})""").bindparams(text=_DEFAULT))
    op.execute(text(f"""
        INSERT INTO tenant_general_assistant (tenant_id, instructions, setup_state)
        SELECT tenant_id, :text, 'reminder' FROM ({_EXISTING}) existing
        ON CONFLICT (tenant_id) DO NOTHING""").bindparams(text=_DEFAULT))
    op.execute("ALTER TABLE tenant_general_assistant FORCE ROW LEVEL SECURITY")


def downgrade() -> None:
    op.execute("ALTER TABLE tenant_general_assistant DROP COLUMN setup_state, DROP COLUMN avatar, DROP COLUMN name")
