/** İzin kataloğu (YT, ADR-092): backend `hisar_core/permissions.py` ile aynı liste — CI eşler
 * (`backend/tests/test_permissions.py`). Arayüz rol adıyla değil izinle karar verir (TL 2026-11-18): yeni rol kod
 * istemez. Yetki backend'de; burası yalnızca arayüz kolaylığı (gösterme / gizleme). */
type PermissionCatalog = readonly [
  "platform.users.view",
  "platform.users.manage",
  "platform.users.owner",
  "platform.roles.view",
  "platform.roles.manage",
  "platform.groups.manage",
  "platform.api_keys.view",
  "platform.api_keys.manage",
  "platform.approvals.review",
  "platform.guardrails.view",
  "platform.guardrails.manage",
  "platform.guardrails.floor",
  "platform.catalog.view",
  "platform.sso.view",
  "platform.sso.manage",
  "platform.sso.groups",
  "platform.settings.manage",
  "content.view_all",
  "studio.assistants.view",
  "studio.assistants.manage",
  "studio.assistants.publish",
  "studio.assistants.delete",
  "studio.skills.view",
  "studio.skills.manage",
  "knowledge.collections.view",
  "knowledge.collections.manage",
  "knowledge.collections.delete",
  "connections.links.own",
  "connections.view",
  "connections.manage",
  "connections.rules.manage",
  "conversations.chat.use",
  "conversations.chat.draft",
  "conversations.feedback.review",
  "conversations.insights.view",
  "conversations.insights.manage",
  "conversations.projects.share_org",
  "evaluation.view",
  "evaluation.manage",
  "harness.tasks.create",
  "harness.tasks.manage_all",
  "harness.tasks.autonomy",
  "harness.tasks.full_autonomy",
  "harness.tasks.limits",
  "harness.actions.manage",
  "harness.webhooks.view",
  "harness.webhooks.manage",
  "harness.memory.personal",
  "harness.memory.shared",
  "harness.files.view_all",
  "analytics.view",
  "analytics.value.manage",
  "analytics.run_detail.view",
  "analytics.run_detail.settings",
  "voice.use",
  "voice.calls.view",
  "voice.lexicon.manage",
  "voice.library.manage",
  "voice.batches.view_all",
  "marketplace.view",
  "marketplace.manage",
  "sandbox.domains.view",
  "sandbox.domains.manage",
  "docgen.templates.manage",
]

export type Perm = PermissionCatalog[number]

/** İzin listesinde bu izin var mı (yazım hatalı izin derlemede yakalanır: `p: Perm`). */
export const hasPerm = (perms: readonly string[] | null | undefined, p: Perm): boolean => !!perms?.includes(p)

/** `me.permissions` (GET /auth/me) genişletilmiş gelir: yönetme okumayı kapsar. */
export function can(me: { permissions?: readonly string[] | null }, perm: Perm): boolean {
  return hasPerm(me.permissions, perm)
}
