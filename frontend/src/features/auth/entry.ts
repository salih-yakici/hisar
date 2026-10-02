/**
 * /auth/me → kullanıcının gitmesi gereken yer (docs/10 › Kayıt ve başvuru). Saf: test edilir.
 *
 * Sıra önemli: etkin kiracı her şeyden önce gelir; e-posta doğrulaması başvurudan önce.
 */
import type { Me } from "./types"

export type Entry =
  | { kind: "app" }
  | { kind: "suspended" }
  | { kind: "verify_email" }
  | { kind: "pending" }
  | { kind: "relogin" }
  | { kind: "rejected" }
  | { kind: "signup" }

export function resolveEntry(me: Me): Entry {
  const tenant = me.tenant
  if (tenant?.status === "active" && me.role) return { kind: "app" }
  if (tenant?.status === "suspended") return { kind: "suspended" }
  if (!me.email_verified) return { kind: "verify_email" }

  if (tenant?.status === "provisioning") return { kind: "pending" }

  // Kiracı rolsüz görünüyorsa (üyelik kaldırılmış) karar yalnızca başvuruya göre verilir
  switch (me.signup?.status) {
    case "pending_approval":
    case "provisioning":
      return { kind: "pending" }
    case "active":
      // Başvuru onaylandı ama oturum eski token'la açıldı: yeniden giriş kiracıyı bağlar (docs/03)
      return { kind: "relogin" }
    case "rejected":
      return { kind: "rejected" }
    default:
      return { kind: "signup" }
  }
}
