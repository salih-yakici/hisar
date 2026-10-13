"""Modüller arası FK'lar kalkar; yerine olay + idempotent tüketici (HS adım 3, K2, ADR-060)

Revision ID: 0048
Revises: 0047

Kalkan (hepsi ON DELETE CASCADE idi):
- assistant_collections (studio) → collections (knowledge)
- conversations (conversations) → assistants (studio), collections (knowledge)
- message_feedback (conversations) → assistants (studio), collections (knowledge)
Silme artık olayla yayılır: knowledge.collection_deleted → studio + conversations, studio.assistant_deleted →
conversations (portal_api/workflows/*/events.py). Modül içi FK'lar ve tenants / users FK'ları kalır (platform
çekirdeği istisnası, ANAYASA §2).
"""
from alembic import op

revision = "0048"
down_revision = "0047"
branch_labels = None
depends_on = None

_FKS = [
    ("assistant_collections", "assistant_collections_collection_fkey", "(tenant_id, collection_id)", "collections"),
    ("conversations", "conversations_tenant_id_assistant_id_fkey", "(tenant_id, assistant_id)", "assistants"),
    ("conversations", "conversations_tenant_id_collection_id_fkey", "(tenant_id, collection_id)", "collections"),
    ("message_feedback", "message_feedback_tenant_id_assistant_id_fkey", "(tenant_id, assistant_id)", "assistants"),
    ("message_feedback", "message_feedback_tenant_id_collection_id_fkey", "(tenant_id, collection_id)",
     "collections"),
]


def upgrade() -> None:
    for table, name, _cols, _ref in _FKS:
        op.execute(f"ALTER TABLE {table} DROP CONSTRAINT {name}")


def downgrade() -> None:
    # Geri dönüş: FK eklenmeden önce yetim bağ kalmamalı (kiracı kiracı, kendi RLS bağlamında)
    op.execute("""
    DO $$
    DECLARE t uuid;
    BEGIN
      FOR t IN SELECT tenant_ids() LOOP
        PERFORM set_config('app.tenant_id', t::text, true);
        DELETE FROM assistant_collections a WHERE tenant_id = t
          AND NOT EXISTS (SELECT 1 FROM collections c WHERE c.tenant_id = t AND c.id = a.collection_id);
        DELETE FROM message_feedback f WHERE tenant_id = t AND (
             (assistant_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM assistants x WHERE x.tenant_id = t
                                                                                   AND x.id = f.assistant_id))
          OR (collection_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM collections x WHERE x.tenant_id = t
                                                                                   AND x.id = f.collection_id)));
        DELETE FROM conversations v WHERE tenant_id = t AND (
             (assistant_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM assistants x WHERE x.tenant_id = t
                                                                                   AND x.id = v.assistant_id))
          OR (collection_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM collections x WHERE x.tenant_id = t
                                                                                   AND x.id = v.collection_id)));
      END LOOP;
      PERFORM set_config('app.tenant_id', '', true);
    END $$""")
    for table, name, cols, ref in _FKS:
        op.execute(f"ALTER TABLE {table} ADD CONSTRAINT {name} FOREIGN KEY {cols} REFERENCES {ref} (tenant_id, id) "
                   "ON DELETE CASCADE")
