"""Kişinin etkin izinleri (YT, ADR-092; TL 2026-11-18: kod rol adıyla karar vermez)

Revision ID: 0101
Revises: 0100

`users.permissions`: kişinin kurum realm'indeki etkin izinleri (sistem ve kurum rolleri, gruplar; kapsananlar dahil,
`hisar_core.permissions.expand`). Oturumu olmayan kararlar (görev sahibinin yetkisi, onaylayıcı adayları) buna bakar.
Yazan: giriş (belirteç), UsersService (rol değişince Keycloak'tan), `kc-sync-realms` (uzlaştırma). İlk değer bugünkü
sistem rolü varsayılanından (aşağıdaki sabit liste; katalog sonra değişse de göç değişmez, uzlaştırma düzeltir).
"""
from alembic import op

revision = "0101"
down_revision = "0100"
branch_labels = None
depends_on = None

_DEFAULTS = {
    "owner": (
        "analytics.value.manage",
        "analytics.view",
        "connections.links.own",
        "connections.manage",
        "connections.rules.manage",
        "connections.view",
        "content.view_all",
        "conversations.chat.draft",
        "conversations.chat.use",
        "conversations.feedback.review",
        "conversations.insights.manage",
        "conversations.insights.view",
        "evaluation.manage",
        "evaluation.view",
        "harness.actions.manage",
        "harness.files.view_all",
        "harness.memory.personal",
        "harness.memory.shared",
        "harness.tasks.autonomy",
        "harness.tasks.create",
        "harness.tasks.full_autonomy",
        "harness.tasks.limits",
        "harness.tasks.manage_all",
        "harness.webhooks.manage",
        "harness.webhooks.view",
        "knowledge.collections.manage",
        "knowledge.collections.view",
        "marketplace.manage",
        "marketplace.view",
        "platform.api_keys.manage",
        "platform.api_keys.view",
        "platform.approvals.review",
        "platform.catalog.view",
        "platform.guardrails.manage",
        "platform.guardrails.view",
        "platform.sso.groups",
        "platform.sso.manage",
        "platform.sso.view",
        "platform.users.manage",
        "platform.users.owner",
        "platform.users.view",
        "sandbox.domains.manage",
        "sandbox.domains.view",
        "studio.assistants.delete",
        "studio.assistants.manage",
        "studio.assistants.publish",
        "studio.assistants.view",
        "studio.skills.manage",
        "studio.skills.view",
        "voice.batches.view_all",
        "voice.calls.view",
        "voice.lexicon.manage",
        "voice.library.manage",
        "voice.use",
    ),
    "admin": (
        "analytics.value.manage",
        "analytics.view",
        "connections.links.own",
        "connections.manage",
        "connections.rules.manage",
        "connections.view",
        "content.view_all",
        "conversations.chat.draft",
        "conversations.chat.use",
        "conversations.feedback.review",
        "conversations.insights.view",
        "evaluation.manage",
        "evaluation.view",
        "harness.actions.manage",
        "harness.files.view_all",
        "harness.memory.personal",
        "harness.memory.shared",
        "harness.tasks.autonomy",
        "harness.tasks.create",
        "harness.tasks.manage_all",
        "harness.webhooks.manage",
        "harness.webhooks.view",
        "knowledge.collections.manage",
        "knowledge.collections.view",
        "marketplace.manage",
        "marketplace.view",
        "platform.api_keys.manage",
        "platform.api_keys.view",
        "platform.approvals.review",
        "platform.catalog.view",
        "platform.guardrails.manage",
        "platform.guardrails.view",
        "platform.sso.groups",
        "platform.sso.view",
        "platform.users.manage",
        "platform.users.view",
        "sandbox.domains.manage",
        "sandbox.domains.view",
        "studio.assistants.manage",
        "studio.assistants.publish",
        "studio.assistants.view",
        "studio.skills.manage",
        "studio.skills.view",
        "voice.batches.view_all",
        "voice.calls.view",
        "voice.lexicon.manage",
        "voice.library.manage",
        "voice.use",
    ),
    "member": (
        "connections.links.own",
        "conversations.chat.use",
        "harness.memory.personal",
        "harness.tasks.create",
        "knowledge.collections.view",
        "platform.catalog.view",
        "studio.assistants.view",
        "voice.use",
    ),
}


def upgrade() -> None:
    op.execute("ALTER TABLE users ADD COLUMN permissions text[] NOT NULL DEFAULT '{}'")
    op.execute("ALTER TABLE users NO FORCE ROW LEVEL SECURITY")       # doldurma bütün kurumlarda
    for role, perms in _DEFAULTS.items():
        values = ", ".join(f"'{p}'" for p in perms)
        op.execute(f"UPDATE users SET permissions = ARRAY[{values}]::text[] WHERE role = '{role}'")
    op.execute("ALTER TABLE users FORCE ROW LEVEL SECURITY")
    op.execute("CREATE INDEX users_permissions ON users USING gin (permissions)")


def downgrade() -> None:
    op.execute("DROP INDEX users_permissions")
    op.execute("ALTER TABLE users DROP COLUMN permissions")
