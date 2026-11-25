/**
 * Rol adları ve kim neyi atayabilir (docs/03 › Kullanıcılar, ADR-015). Arayüz kolaylığı; yetkiyi backend denetler
 * (require_can_assign, last_owner). Karar işlemi yapanın izinleriyle (rol adı değil, YT; TL 2026-11-18).
 */
import { hasPerm } from "@/lib/permissions"
import { ROLE_INFO, isRole } from "@/lib/roles"
import type { Role } from "./types"

export { roleLabel } from "@/lib/roles"

/** Atanabilir roller, gösterim sırasıyla; etiket ve açıklama `lib/roles.ts`'ten. */
export const ROLES: { value: Role; label: string; description: string }[] = Object.entries(ROLE_INFO).flatMap(
  ([value, info]) => (isRole(value) ? [{ value, ...info }] : [])
)

export const canManageUsers = (actor: readonly string[]) => hasPerm(actor, "platform.users.manage")

/** Sahip rolünü yalnızca `platform.users.owner` izni olan verir / değiştirir / kaldırır. */
export function assignableRoles(actor: readonly string[]) {
  return ROLES.filter((r) => r.value !== "owner" || hasPerm(actor, "platform.users.owner"))
}

export function canEditUser(actor: readonly string[], target: Role) {
  return canManageUsers(actor) && (target !== "owner" || hasPerm(actor, "platform.users.owner"))
}
