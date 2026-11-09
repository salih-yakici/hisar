"""Ses kanalı (SES S6, ADR-089): koşu ve araç kuralı kanallarına `voice`

Revision ID: 0090
Revises: 0089

Sesli görüşmede harness koşusu `voice` kanalındadır (yazma araçları bu kanalda yok; kurum kuralları okuma araçlarını
bu kanalda ayrıca daraltabilir).
"""
from alembic import op

revision = "0090"
down_revision = "0089"
branch_labels = None
depends_on = None

_OLD = "'portal', 'api', 'embed', 'eval', 'preview', 'task'"
_NEW = "'portal', 'api', 'embed', 'eval', 'preview', 'task', 'voice'"


def _set(values: str) -> None:
    op.execute("ALTER TABLE runs DROP CONSTRAINT runs_channel_check")
    op.execute(f"ALTER TABLE runs ADD CONSTRAINT runs_channel_check CHECK (channel IN ({values}))")
    op.execute("ALTER TABLE tool_rules DROP CONSTRAINT tool_rules_channels_check")
    op.execute(f"ALTER TABLE tool_rules ADD CONSTRAINT tool_rules_channels_check CHECK (channels <@ ARRAY[{values}])")


def upgrade() -> None:
    _set(_NEW)


def downgrade() -> None:
    op.execute("UPDATE tool_rules SET channels = array_remove(channels, 'voice')")
    op.execute("DELETE FROM runs WHERE channel = 'voice'")
    _set(_OLD)
