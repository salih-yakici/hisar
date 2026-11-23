/**
 * Rol adları ve kim neyi atayabilir (docs/03 › Kullanıcılar, ADR-015). Arayüz kolaylığı; yetkiyi backend denetler
 * (require_can_assign, last_owner). Karar işlemi yapanın izinleriyle (rol adı değil, YT; TL 2026-11-18).
 */
import { k } from "@/lib/i18n"
import type { Role } from "./types"
import { hasPerm } from "@/lib/permissions"

export const ROLES: { value: Role; label: string; description: string }[] = [
  { value: "member", label: k("Üye"), description: k("Asistanları ve dokümanları kullanır; ayarları değiştiremez.") },
  { value: "admin", label: k("Yönetici"), description: k("Anahtar, kişi ve koleksiyonları yönetir.") },
  {
    value: "owner",
    label: k("Sahip"),
    description: k("Yönetici yetkileri + sahip atama. Kurumda en az bir sahip kalır."),
  },
]

export const roleLabel = (role: Role) => ROLES.find((r) => r.value === role)?.label ?? role

export const canManageUsers = (actor: readonly string[]) => hasPerm(actor, "platform.users.manage")

/** Sahip rolünü yalnızca `platform.users.owner` izni olan verir / değiştirir / kaldırır. */
export function assignableRoles(actor: readonly string[]) {
  return ROLES.filter((r) => r.value !== "owner" || hasPerm(actor, "platform.users.owner"))
}

export function canEditUser(actor: readonly string[], target: Role) {
  return canManageUsers(actor) && (target !== "owner" || hasPerm(actor, "platform.users.owner"))
}
