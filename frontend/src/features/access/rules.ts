/**
 * Yetki yükseltme yasağının arayüz karşılığı (YT2 K4; backend `modules/platform/domain/roles.py`). Yalnızca önceden
 * göstermek için: devre dışı kontrol + gerekçe. Karar sunucunun; burada yanlış "izinli" görünen işlem sunucudan
 * `permission_not_held` / `self_access_change` döner ve Türkçe mesajla gösterilir. `actor` = GET /auth/me izinleri
 * (kapsananlarla genişletilmiş gelir: `x.manage` taşıyan `x.view`'u da taşır).
 */
import { k } from "@/lib/i18n"
import type { TenantGroup, TenantRole } from "./types"
import { hasPerm } from "@/lib/permissions"

type Perms = readonly string[]

export const canViewRoles = (actor: Perms) => hasPerm(actor, "platform.roles.view")
export const canManageRoles = (actor: Perms) => hasPerm(actor, "platform.roles.manage")
export const canManageGroups = (actor: Perms) => hasPerm(actor, "platform.groups.manage")
/** Grubun SSO eşlemesi (YT2 K7): görmek SSO ayarını görmeyi, yazmak SSO grup eşlemesini ve grup yönetimini ister. */
export const canViewGroupSso = (actor: Perms) => hasPerm(actor, "platform.sso.view")
export const canMapGroupSso = (actor: Perms) =>
  hasPerm(actor, "platform.sso.groups") && hasPerm(actor, "platform.groups.manage")
/** Kişiye kurum rolü vermek kullanıcı yönetimi ister (docs/03). */
export const canGrantToUsers = (actor: Perms) => hasPerm(actor, "platform.users.manage")

/** Kişinin taşımadığı izinler (sıralı). */
export function missingPermissions(actor: Perms, permissions: Iterable<string>): string[] {
  const held = new Set(actor)
  return [...new Set(permissions)].filter((p) => !held.has(p)).sort()
}

/** Rol formunda bu izne dokunabilir mi (koyamaz da çıkaramaz da — K4: eklenen ya da çıkarılan izin kişide olmalı). */
export const canToggle = (actor: Perms, permission: string) => actor.includes(permission)

/** Rolü (izinleriyle) bir kişiye / gruba verebilir mi; veremezse gerekçe (çeviri anahtarı). */
export function grantBlock(actor: Perms, role: Pick<TenantRole, "system" | "permissions">): string | null {
  if (role.system) return k("Sistem rolü kişiye Kullanıcılar ekranından verilir.")
  if (missingPermissions(actor, role.permissions).length)
    return k("Bu rolde senin taşımadığın izinler var; veremez ya da alamazsın.")
  return null
}

/** Grubun rollerinden gelen izinler (gruba üye eklemek / çıkarmak bu izinleri kişide ister). */
export function groupPermissions(group: TenantGroup, roles: readonly TenantRole[]): string[] {
  const byKey = new Map(roles.map((r) => [r.key, r]))
  return [...new Set(group.roles.flatMap((key) => byKey.get(key)?.permissions ?? []))]
}

/** Rol düzenleme / silme engeli (gerekçe çeviri anahtarı) ya da null. */
export function roleEditBlock(actor: Perms, role: TenantRole): string | null {
  if (role.system) return k("Sistem rolleri değiştirilemez; farklı bir izin kümesi için kendi rolünü oluştur.")
  if (!canManageRoles(actor)) return k("Rolleri düzenleme yetkin yok.")
  return null
}

/** Rol silmek: rolün bütün izinleri kişide olmalı (çıkarılan izinler gibi). */
export function roleDeleteBlock(actor: Perms, role: TenantRole): string | null {
  const block = roleEditBlock(actor, role)
  if (block) return block
  if (missingPermissions(actor, role.permissions).length)
    return k("Bu rolde senin taşımadığın izinler var; silemezsin.")
  return null
}

export const sameEmail = (a: string, b: string) => a.toLowerCase() === b.toLowerCase()
