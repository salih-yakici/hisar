/**
 * Rol adları ve kim neyi atayabilir (docs/03 › Kullanıcılar, ADR-015). Arayüz kolaylığı;
 * yetkiyi backend denetler (require_can_assign, last_owner).
 */
import { k } from "@/lib/i18n"
import type { Role } from "./types"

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

export const canManageUsers = (actor: Role | null | undefined) => actor === "owner" || actor === "admin"

/** Sahip rolünü yalnızca sahip verir/değiştirir/kaldırır. */
export function assignableRoles(actor: Role | null | undefined) {
  return ROLES.filter((r) => r.value !== "owner" || actor === "owner")
}

export function canEditUser(actor: Role | null | undefined, target: Role) {
  return canManageUsers(actor) && (target !== "owner" || actor === "owner")
}
