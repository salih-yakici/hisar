"""Kaynak düzeyinde yetki (YT3): kademe grupları, koleksiyon arşivi, doküman Silinenler'i

Revision ID: 0104
Revises: 0103

Kayıt defteri `hisar_core/resource_access.py` `RESOURCES` (K6: kaydın yanında dizi sütunları, ayrı bağ tablosu yok).
- assistants, collections: `view_groups` (görür), `edit_groups` (düzenler), `delete_groups` (siler); `allowed_groups`
  (kullanır) var olan, anlamı aynen.
- installations, mcp_connections, voice_profiles: `allowed_groups` (kullanır; boş = kurumdaki herkes, bugünkü gibi).
- collections.archived_at / archived_by (K12 b): arşivdeki koleksiyon aramada ve asistanlarda kullanılmaz; kim
  kimlik `sub`'ı (asistan arşiviyle aynı, 0065).
- documents.deleted_at / deleted_by (K12 c): Silinenler; süre dolunca süpürücü kalıcı siler.
Yalnızca sütun ekler: var olan kayıtlar etkin ve bugünkü erişimiyle kalır. RLS politikaları aynen (satır süzgeci
tenant_id; yeni sütun politikayı değiştirmez).
"""
from alembic import op

revision = "0104"
down_revision = "0103"
branch_labels = None
depends_on = None

_GROUPS = {
    "assistants": ("view_groups", "edit_groups", "delete_groups"),
    "collections": ("view_groups", "edit_groups", "delete_groups"),
    "installations": ("allowed_groups",),
    "mcp_connections": ("allowed_groups",),
    "voice_profiles": ("allowed_groups",),
}


def upgrade() -> None:
    for table, columns in _GROUPS.items():
        op.execute(f"ALTER TABLE {table} " + ", ".join(
            f"ADD COLUMN {c} text[] NOT NULL DEFAULT '{{}}'" for c in columns))
    op.execute("ALTER TABLE collections ADD COLUMN archived_at timestamptz, "
               "ADD COLUMN archived_by text CHECK (length(archived_by) <= 200)")
    op.execute("ALTER TABLE documents ADD COLUMN deleted_at timestamptz, "
               "ADD COLUMN deleted_by text CHECK (length(deleted_by) <= 200)")
    # Süpürücü süresi dolanı arar; Silinenler sekmesi koleksiyon başına listeler
    op.execute("CREATE INDEX documents_deleted_idx ON documents (tenant_id, deleted_at) WHERE deleted_at IS NOT NULL")


def downgrade() -> None:
    op.execute("DROP INDEX documents_deleted_idx")
    op.execute("ALTER TABLE documents DROP COLUMN deleted_by, DROP COLUMN deleted_at")
    op.execute("ALTER TABLE collections DROP COLUMN archived_by, DROP COLUMN archived_at")
    for table, columns in _GROUPS.items():
        op.execute(f"ALTER TABLE {table} " + ", ".join(f"DROP COLUMN {c}" for c in columns))
