"""conversations: proje paylaşımı, sürüm kilidi, sohbet bağı (PPY Aşama 2, ADR-110 Ek 1)

- `project_shares`: sahibin verdiği yetki. Özne tam olarak biri: kişi (`user_id`), grup yolu (`group_path`; alt gruplar
  uygulamada) ya da bütün kurum (`everyone`, yalnızca `view`). Proje + özne başına tek satır. Proje ya da kişi silinince
  CASCADE; grup silinince uygulama siler (`GroupReferences`). RLS + FORCE, `hisar_ro` okuyamaz. `users`'ta
  `(tenant_id, id)` benzersizliği yok ve FK denetimi RLS'e bakmaz: kişinin bu kurumda olduğunu servis denetler.
- `projects.version`, `project_prompts.version`: aynı anda düzenleme kilidi (`UPDATE … WHERE version = :v`).
- `projects.instructions_by_other`: kayıtlı talimatı en son sahibi olmayan biri değiştirdi. Var olan satırda hayır:
  bugüne kadar yalnızca sahibi yazabiliyordu.
- `conversations_project`: bileşik sahiplik anahtarı (kurum, kişi, proje) yerine (kurum, proje), `ON DELETE SET NULL
  (project_id)`: proje ya da sahibi silinince başkasının sohbeti projesiz kalır. Sahibin sohbetlerini proje silme
  servisi açıkça siler. Kimin hangi projede sohbet açabileceğini uygulamadaki tek yetki kuralı belirler (security
  şart 2.3).

BAKIM PENCERESİ: göçten sonra çalışan eski portal proje silerse sahibin sohbetleri silinmez, projesiz kalır. Göçler tek
işlemde koştuğu için `NOT VALID` + `VALIDATE` kilidi kısaltmaz. Uygulama servisleri göçten önce durur; pencereyi
`infra/host/maintenance-required` kendiliğinden açar.

Geri alma: paylaşımlar düşer; projesi başkasının olan sohbetlerin bağı boşaltılır (sohbet kalır), eski anahtar döner.

Revision ID: 0131
Revises: 0130
"""
from alembic import op

revision = "0131"
down_revision = "0130"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("""
    CREATE TABLE project_shares (
      tenant_id   uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
      id          uuid NOT NULL DEFAULT gen_random_uuid(),
      project_id  uuid NOT NULL,
      user_id     uuid REFERENCES users(id) ON DELETE CASCADE,
      group_path  text CHECK (length(group_path) BETWEEN 1 AND 200),
      everyone    boolean NOT NULL DEFAULT false,
      level       text NOT NULL CHECK (level IN ('view', 'edit')),
      created_at  timestamptz NOT NULL DEFAULT now(),
      PRIMARY KEY (tenant_id, id),
      FOREIGN KEY (tenant_id, project_id) REFERENCES projects (tenant_id, id) ON DELETE CASCADE,
      CONSTRAINT project_shares_one_subject CHECK (num_nonnulls(user_id, group_path) + everyone::int = 1),
      CONSTRAINT project_shares_everyone_views CHECK (NOT everyone OR level = 'view')
    )""")
    op.execute("CREATE UNIQUE INDEX project_shares_user ON project_shares (tenant_id, project_id, user_id) "
               "WHERE user_id IS NOT NULL")
    op.execute("CREATE UNIQUE INDEX project_shares_group ON project_shares (tenant_id, project_id, group_path) "
               "WHERE group_path IS NOT NULL")
    op.execute("CREATE UNIQUE INDEX project_shares_everyone ON project_shares (tenant_id, project_id) WHERE everyone")
    op.execute("CREATE INDEX project_shares_by_user ON project_shares (tenant_id, user_id) WHERE user_id IS NOT NULL")
    op.execute("CREATE INDEX project_shares_by_group ON project_shares (tenant_id, group_path) "
               "WHERE group_path IS NOT NULL")
    op.execute("ALTER TABLE project_shares ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE project_shares FORCE ROW LEVEL SECURITY")
    op.execute(f"""CREATE POLICY project_shares_tenant ON project_shares
                   USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")
    op.execute("REVOKE ALL ON project_shares FROM hisar_ro")
    op.execute("ALTER TABLE projects ADD COLUMN version integer NOT NULL DEFAULT 1, "
               "ADD COLUMN instructions_by_other boolean NOT NULL DEFAULT false")
    op.execute("ALTER TABLE project_prompts ADD COLUMN version integer NOT NULL DEFAULT 1")
    op.execute("ALTER TABLE conversations DROP CONSTRAINT conversations_project")
    op.execute("""ALTER TABLE conversations ADD CONSTRAINT conversations_project
                  FOREIGN KEY (tenant_id, project_id) REFERENCES projects (tenant_id, id)
                  ON DELETE SET NULL (project_id)""")


def downgrade() -> None:
    op.execute("ALTER TABLE conversations DROP CONSTRAINT conversations_project")
    # FORCE RLS: bağ boşaltma bütün kurumlarda (0108 emsali)
    op.execute("ALTER TABLE conversations NO FORCE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE projects NO FORCE ROW LEVEL SECURITY")
    op.execute("""UPDATE conversations c SET project_id = NULL FROM projects p
                   WHERE p.tenant_id = c.tenant_id AND p.id = c.project_id AND p.user_id <> c.user_id""")
    op.execute("ALTER TABLE projects FORCE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE conversations FORCE ROW LEVEL SECURITY")
    op.execute("""ALTER TABLE conversations ADD CONSTRAINT conversations_project
                  FOREIGN KEY (tenant_id, user_id, project_id) REFERENCES projects (tenant_id, user_id, id)
                  ON DELETE CASCADE""")
    op.execute("ALTER TABLE project_prompts DROP COLUMN version")
    op.execute("ALTER TABLE projects DROP COLUMN instructions_by_other, DROP COLUMN version")
    op.execute("DROP TABLE project_shares")
