"""studio: genel sohbet yetenek anahtarları ve genel sohbete bağlı koleksiyonlar (GY, ADR-037 eki)

- `tenant_general_assistant`'a kurum anahtarları: `code_exec`, `file_upload`, `documents`, `user_memory` varsayılan
  açık, `web_search` varsayılan kapalı (K1). Satırı olmayan kurum aynı varsayılanı kodda görür
  (`GeneralAssistantSettings`; eşitliği test denetler).
- `general_assistant_collections (tenant_id, collection_id)`: kurumun genel sohbete bağladığı koleksiyonlar. Yalnızca
  `tenants` FK'sı (modüller arası FK yok, ADR-060): koleksiyon silinince bağı studio'nun olay tüketicisi kaldırır
  (`studio.on_collection_deleted`), yetim bağ bütünlük göstergesinde görünür. Okuma çalışmada kullanıcının
  erişimiyle süzülür.
- RLS + FORCE (USING ve WITH CHECK); hisar_ro kapalı. hisar_app SELECT, INSERT, DELETE (bağ bütünüyle yeniden yazılır).

Revision ID: 0122
Revises: 0121
"""
from alembic import op

revision = "0122"
down_revision = "0121"
branch_labels = None
depends_on = None

_CURRENT_TENANT = "NULLIF(current_setting('app.tenant_id', true), '')::uuid"
SWITCHES = {"code_exec": "true", "file_upload": "true", "documents": "true", "user_memory": "true",
            "web_search": "false"}


def upgrade() -> None:
    op.execute("ALTER TABLE tenant_general_assistant "
               + ", ".join(f"ADD COLUMN {c} boolean NOT NULL DEFAULT {d}" for c, d in SWITCHES.items()))
    op.execute("""
    CREATE TABLE general_assistant_collections (
      tenant_id      uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
      collection_id  uuid NOT NULL,
      PRIMARY KEY (tenant_id, collection_id)
    )""")
    op.execute("ALTER TABLE general_assistant_collections ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE general_assistant_collections FORCE ROW LEVEL SECURITY")
    op.execute(f"""CREATE POLICY general_assistant_collections_tenant ON general_assistant_collections
                   USING (tenant_id = {_CURRENT_TENANT}) WITH CHECK (tenant_id = {_CURRENT_TENANT})""")
    op.execute("REVOKE ALL ON general_assistant_collections FROM hisar_app, hisar_ro")
    op.execute("GRANT SELECT, INSERT, DELETE ON general_assistant_collections TO hisar_app")


def downgrade() -> None:
    op.execute("DROP TABLE general_assistant_collections")
    op.execute("ALTER TABLE tenant_general_assistant " + ", ".join(f"DROP COLUMN {c}" for c in SWITCHES))
