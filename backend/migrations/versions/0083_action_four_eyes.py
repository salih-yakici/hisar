"""Asistan işlemine dört göz (KK-B): kurum kuralının `second` sonucu, onaylayıcılar, ikinci onay

Revision ID: 0083
Revises: 0082

- `tool_rules.effect` += `second`; `tool_rules.approvers`: onaylayabilecek yöneticiler (kullanıcı kimliği; boş =
  isteyenden başka herhangi bir owner/admin).
- `mcp_pending_actions`: `four_eyes` (kural ikinci onay istedi), `approvers` (kuraldan dondurulmuş), `second_request`
  (Onay istekleri'ndeki istek), `second_by` / `second_at` (onaylayan; agent-service yürütmeden önce buna bakar).
- `change_requests.kind` += `agent_action`.
"""
from alembic import op

revision = "0083"
down_revision = "0082"
branch_labels = None
depends_on = None

_EFFECTS = "'allow', 'approve', 'deny', 'auto'"
_KINDS = ("'assistant_publish', 'assistant_promote', 'mcp_write_tools', 'skill_publish', 'tool_rules', "
          "'publish_rules', 'task_autonomy'")


def _checks(effect: str, kind: str) -> None:
    op.execute("ALTER TABLE tool_rules DROP CONSTRAINT tool_rules_effect_check")
    op.execute(f"ALTER TABLE tool_rules ADD CONSTRAINT tool_rules_effect_check CHECK (effect IN ({_EFFECTS}{effect}))")
    op.execute("ALTER TABLE change_requests DROP CONSTRAINT change_requests_kind_check")
    op.execute("ALTER TABLE change_requests ADD CONSTRAINT change_requests_kind_check "
               f"CHECK (kind IN ({_KINDS}{kind}))")


def upgrade() -> None:
    _checks(", 'second'", ", 'agent_action'")
    op.execute("""ALTER TABLE tool_rules ADD COLUMN approvers text[] NOT NULL DEFAULT '{}'
                  CHECK (cardinality(approvers) <= 20)""")
    op.execute("""
    ALTER TABLE mcp_pending_actions
      ADD COLUMN four_eyes boolean NOT NULL DEFAULT false,
      ADD COLUMN approvers text[] NOT NULL DEFAULT '{}' CHECK (cardinality(approvers) <= 20),
      ADD COLUMN second_request uuid,
      ADD COLUMN second_by text CHECK (length(second_by) BETWEEN 1 AND 200),
      ADD COLUMN second_at timestamptz,
      ADD CONSTRAINT mcp_pending_actions_second_other CHECK (second_by IS DISTINCT FROM user_subject)
    """)


def downgrade() -> None:
    op.execute("DELETE FROM change_requests WHERE kind = 'agent_action'")
    op.execute("UPDATE tool_rules SET effect = 'approve' WHERE effect = 'second'")
    op.execute("""
    ALTER TABLE mcp_pending_actions
      DROP CONSTRAINT mcp_pending_actions_second_other,
      DROP COLUMN second_at, DROP COLUMN second_by, DROP COLUMN second_request, DROP COLUMN approvers,
      DROP COLUMN four_eyes
    """)
    op.execute("ALTER TABLE tool_rules DROP COLUMN approvers")
    _checks("", "")
