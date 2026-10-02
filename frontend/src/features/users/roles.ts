/**
 * Rol adları ve kim neyi atayabilir (docs/03 › Kullanıcılar, ADR-015). Arayüz kolaylığı;
 * yetkiyi backend denetler (require_can_assign, last_owner).
 */
import type { Role } from "./types"

export const ROLES: { value: Role; label: string; description: string }[] = [
  { value: "member", label: "Üye", description: "Asistanları ve dokümanları kullanır; ayarları değiştiremez." },
  { value: "admin", label: "Yönetici", description: "Anahtar, kişi ve koleksiyonları yönetir." },
  { value: "owner", label: "Sahip", description: "Yönetici yetkileri + sahip atama. Kurumda en az bir sahip kalır." },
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
