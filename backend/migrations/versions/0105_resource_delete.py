"""Kaynak düzeyinde kalıcı silmeye dört göz (YT3 K13): `change_requests.kind` += `resource_delete`

Revision ID: 0105
Revises: 0104

Kurumda dört göz açıkken kaynakta `siler` kademesiyle (modül izni olmadan) istenen kalıcı silme (arşivdeki koleksiyon
ya da asistan) istek olur; onaylanınca aynı servis çağrısı yürür. Yalnızca CHECK kısıtı genişler.
"""
from alembic import op

revision = "0105"
down_revision = "0104"
branch_labels = None
depends_on = None

_KINDS = ("'assistant_publish', 'assistant_promote', 'mcp_write_tools', 'skill_publish', 'tool_rules', "
          "'publish_rules', 'task_autonomy', 'agent_action'")


def _check(extra: str) -> None:
    op.execute("ALTER TABLE change_requests DROP CONSTRAINT change_requests_kind_check")
    op.execute("ALTER TABLE change_requests ADD CONSTRAINT change_requests_kind_check "
               f"CHECK (kind IN ({_KINDS}{extra}))")


def upgrade() -> None:
    _check(", 'resource_delete'")


def downgrade() -> None:
    op.execute("DELETE FROM change_requests WHERE kind = 'resource_delete'")
    _check("")
