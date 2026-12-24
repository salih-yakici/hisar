"""conversations: kişisel projeler (KPA adım 2, ADR-110)

- `projects`: kullanıcının kendi projesi — ad (1–80) ve kalıcı talimat (en çok 4000; etkin sınır kurumun
  `project_instructions_chars` kısıtı). RLS + FORCE (kurum ayrımı); KULLANICI ayrımı uygulamada (`user_id = aktör`,
  kurum yöneticisi dahil başkası 404; göç 0022 emsali). Kullanıcı silinince CASCADE. Ad ve talimat müşteri içeriği:
  `hisar_ro` okuyamaz; içerik loglanmaz (ANAYASA §7.7).
- `conversations.project_id`: projenin sohbeti; bileşik FK `(tenant_id, user_id, project_id)` → `projects (tenant_id,
  user_id, id)`: sohbet yalnızca sahibinin projesine bağlanır (veritabanında da). Proje silinince sohbetleri,
  iletileri, ekleri ve geri bildirimi CASCADE ile gider. Yalnızca genel sohbet (`target_kind = 'general'`).
  Mevcut satırlar proje dışı (`project_id` boş); davranış değişmez.

Geri alma: sütun ve bağ kalkar (proje sohbetleri proje dışı genel sohbet olarak kalır), tablo düşer.

Revision ID: 0128
Revises: 0127
"""
from alembic import op

revision = "0128"
down_revision = "0127"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("""
    CREATE TABLE projects (
      tenant_id     uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
      id            uuid NOT NULL DEFAULT gen_random_uuid(),
      user_id       uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
      name          text NOT NULL CHECK (length(name) BETWEEN 1 AND 80),
      instructions  text NOT NULL DEFAULT '' CHECK (length(instructions) <= 4000),
      created_at    timestamptz NOT NULL DEFAULT now(),
      updated_at    timestamptz NOT NULL DEFAULT now(),
      PRIMARY KEY (tenant_id, id),
      UNIQUE (tenant_id, user_id, id)
    )""")
    op.execute("CREATE INDEX projects_user_recent ON projects (tenant_id, user_id, updated_at DESC)")
    op.execute("ALTER TABLE projects ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE projects FORCE ROW LEVEL SECURITY")
    op.execute(f"""CREATE POLICY projects_tenant ON projects
                   USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")
    op.execute("REVOKE ALL ON projects FROM hisar_ro")
    op.execute("ALTER TABLE conversations ADD COLUMN project_id uuid")
    op.execute("""ALTER TABLE conversations ADD CONSTRAINT conversations_project
                  FOREIGN KEY (tenant_id, user_id, project_id) REFERENCES projects (tenant_id, user_id, id)
                  ON DELETE CASCADE""")
    op.execute("""ALTER TABLE conversations ADD CONSTRAINT conversations_project_general
                  CHECK (project_id IS NULL OR target_kind = 'general')""")
    op.execute("CREATE INDEX conversations_project ON conversations (tenant_id, project_id) "
               "WHERE project_id IS NOT NULL")


def downgrade() -> None:
    op.execute("DROP INDEX conversations_project")
    op.execute("ALTER TABLE conversations DROP CONSTRAINT conversations_project_general")
    op.execute("ALTER TABLE conversations DROP CONSTRAINT conversations_project")
    op.execute("ALTER TABLE conversations DROP COLUMN project_id")
    op.execute("DROP TABLE projects")
