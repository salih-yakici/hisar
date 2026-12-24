"""conversations: proje talimatı 20.000 karakter, projenin hazır prompt'ları (PPY Aşama 1, ADR-110 Ek 1)

- `projects.instructions`: saklama tavanı 4.000 → 20.000 (etkin sınır kurumun `project_instructions_chars` kısıtı).
  Yalnızca genişler; var olan satır değişmez.
- `project_prompts`: projenin hazır prompt'u — ad (1–80) ve metin (1–100.000; etkin sınır kurumun
  `chat_message_max_chars` kısıtı). Proje silinince CASCADE. RLS + FORCE (kurum ayrımı); KULLANICI ayrımı uygulamada:
  her işlem önce projenin sahibini denetler. Ad ve metin müşteri içeriği: `hisar_ro` okuyamaz; loglanmaz (ANAYASA §7.7).

Geri alma: `project_prompts` düşer. Eski talimat CHECK'i (≤ 4.000) `NOT VALID` eklenir: 4.000'den uzun talimat kesilmez
ve satır okunur, ama Postgres `NOT VALID` CHECK'i yeni yazılan her satır sürümünde denetler — talimatı uzun kalan
projenin SONRAKİ HER GÜNCELLEMESİ (yalnızca ad değişikliği dahil) reddedilir, talimat kısaltılana ya da göç yeniden
çıkana kadar. Yeniden çıkış uzun talimatla geçer.

Revision ID: 0130
Revises: 0129
"""
from alembic import op

revision = "0130"
down_revision = "0129"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"


def upgrade() -> None:
    op.execute("ALTER TABLE projects DROP CONSTRAINT projects_instructions_check")
    op.execute("ALTER TABLE projects ADD CONSTRAINT projects_instructions_check CHECK (length(instructions) <= 20000)")
    op.execute("""
    CREATE TABLE project_prompts (
      tenant_id   uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
      id          uuid NOT NULL DEFAULT gen_random_uuid(),
      project_id  uuid NOT NULL,
      name        text NOT NULL CHECK (length(name) BETWEEN 1 AND 80),
      body        text NOT NULL CHECK (length(body) BETWEEN 1 AND 100000),
      created_at  timestamptz NOT NULL DEFAULT now(),
      updated_at  timestamptz NOT NULL DEFAULT now(),
      PRIMARY KEY (tenant_id, id),
      FOREIGN KEY (tenant_id, project_id) REFERENCES projects (tenant_id, id) ON DELETE CASCADE
    )""")
    op.execute("CREATE INDEX project_prompts_project ON project_prompts (tenant_id, project_id, created_at)")
    op.execute("ALTER TABLE project_prompts ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE project_prompts FORCE ROW LEVEL SECURITY")
    op.execute(f"""CREATE POLICY project_prompts_tenant ON project_prompts
                   USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")
    op.execute("REVOKE ALL ON project_prompts FROM hisar_ro")


def downgrade() -> None:
    op.execute("DROP TABLE project_prompts")
    op.execute("ALTER TABLE projects DROP CONSTRAINT projects_instructions_check")
    op.execute("ALTER TABLE projects ADD CONSTRAINT projects_instructions_check "
               "CHECK (length(instructions) <= 4000) NOT VALID")
