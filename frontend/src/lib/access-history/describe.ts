/**
 * Erişim geçmişi satırının cümlesi (EG): "Ayşe, Mehmet kişisine Asistan tasarımcısı rolünü verdi". Rol adı görünen
 * adıyla (kurum rolü) ya da sistem rolü etiketiyle; işlemi yapan yoksa "Sistem", kurumdan çıkmış kişi adıyla değil.
 */
import { k } from "@/lib/i18n"
import { SYSTEM_ROLE_LABELS, parseRoleName } from "@/lib/permission-labels"
import type { AccessEvent, AccessPerson } from "./api"
import { lookup } from "@/lib/lookup"

type T = (key: string, values?: Record<string, unknown>) => string

/** `user.access_changed` nedeni: tetikleyen olay ya da giriş / eşitleme */
export const CAUSE_LABELS = {
  "role.granted": k("rol verildi"),
  "role.revoked": k("rol alındı"),
  "role.updated": k("rolün izinleri değişti"),
  "role.deleted": k("rol silindi"),
  "group.member_added": k("gruba eklendi"),
  "group.member_removed": k("gruptan çıkarıldı"),
  "group.roles_set": k("grubun rolleri değişti"),
  "group.deleted": k("grup silindi"),
  "user.invited": k("davet"),
  "user.updated": k("sistem rolü değişti"),
  login: k("girişte fark"),
  sso_login: k("kurumsal girişte fark"),
  reconcile: k("eşitleme"),
} as const

export interface DescribeContext {
  t: T
  /** Kurum rolünün görünen adı (`rol:k-<anahtar>` → ad); bilinmiyorsa anahtar */
  roleName: (key: string) => string | undefined
}

export function roleText(name: string | null | undefined, ctx: DescribeContext): string {
  if (!name) return "—"
  const parsed = parseRoleName(name)
  if (!parsed) return ctx.t(lookup(SYSTEM_ROLE_LABELS, name) ?? name)
  if (parsed.system) return ctx.t(lookup(SYSTEM_ROLE_LABELS, parsed.key) ?? parsed.key)
  return ctx.roleName(parsed.key) || parsed.key
}

export function personText(p: AccessPerson | null | undefined, t: T): string {
  if (!p) return t("Sistem")
  return p.email ?? t("kurumdan çıkmış bir kişi")
}

export function describeAccessEvent(e: AccessEvent, ctx: DescribeContext): string {
  const { t } = ctx
  const actor = personText(e.actor, t)
  const target = e.target ? personText(e.target, t) : t("bir kişi")
  const role = roleText(e.via, ctx)
  const group = e.via ?? ""
  switch (e.action) {
    case "role.created":
      return t("{{actor}}, {{role}} rolünü oluşturdu", { actor, role })
    case "role.updated":
      return t("{{actor}}, {{role}} rolünün izinlerini değiştirdi", { actor, role })
    case "role.deleted":
      return t("{{actor}}, {{role}} rolünü sildi", { actor, role })
    case "role.granted":
      return t("{{actor}}, {{target}} kişisine {{role}} rolünü verdi", { actor, target, role })
    case "role.revoked":
      return t("{{actor}}, {{target}} kişisinden {{role}} rolünü aldı", { actor, target, role })
    case "group.created":
      return t("{{actor}}, {{group}} grubunu açtı", { actor, group })
    case "group.deleted":
      return t("{{actor}}, {{group}} grubunu sildi", { actor, group })
    case "group.member_added":
      return t("{{actor}}, {{target}} kişisini {{group}} grubuna ekledi", { actor, target, group })
    case "group.member_removed":
      return t("{{actor}}, {{target}} kişisini {{group}} grubundan çıkardı", { actor, target, group })
    case "group.roles_set":
      return t("{{actor}}, {{group}} grubunun rollerini değiştirdi", { actor, group })
    case "group.sso_set":
      return t("{{actor}}, {{group}} grubunun kurumsal giriş kuralını değiştirdi", { actor, group })
    case "user.invited":
      return t("{{actor}}, {{target}} kişisini {{to}} olarak davet etti", {
        actor,
        target,
        to: roleText(e.role, ctx),
      })
    case "user.updated":
      return e.role && e.from_role && e.role !== e.from_role
        ? t("{{actor}}, {{target}} kişisinin sistem rolünü {{from}} → {{to}} yaptı", {
            actor,
            target,
            from: roleText(e.from_role, ctx),
            to: roleText(e.role, ctx),
          })
        : t("{{actor}}, {{target}} kişisini güncelledi", { actor, target })
    case "user.removed":
      return t("{{actor}}, {{target}} kişisini kurumdan çıkardı", { actor, target })
    case "user.role_reconciled":
      return t("Eşitleme, {{target}} kişisinin sistem rolünü {{to}} yaptı", { target, to: roleText(e.role, ctx) })
    case "user.sso_joined":
      return t("{{target}} kurumsal girişle ilk kez katıldı", { target })
    case "user.access_changed": {
      const cause = e.cause ? t(lookup(CAUSE_LABELS, e.cause) ?? e.cause) : ""
      const via = e.via ? (parseRoleName(e.via) ? roleText(e.via, ctx) : e.via) : ""
      return t("{{target}} kişisinin erişimi değişti ({{why}})", {
        target,
        why: [cause, via].filter(Boolean).join(" · "),
      })
    }
    default:
      return e.action
  }
}
