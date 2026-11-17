/** Kimlik adresleri — veri çekmez, yalnızca URL üretir. */
import { currentLanguage } from "@/lib/i18n"

export const API_BASE = "/api"

/** Keycloak girişine tam sayfa yönlendirme; dönüşte aynı yere gelinir. Giriş sayfası seçili dilde (ADR-023).
 * `email` verilirse sunucu kurumu bulur ve kurumun realm'ine gider (YT1, ADR-092); yoksa başvuru realm'i. */
export function loginUrl(
  next: string = window.location.pathname + window.location.search,
  register = false,
  email?: string
) {
  const lang = currentLanguage()
  const hint = email && !register ? `&email=${encodeURIComponent(email)}` : ""
  return `${API_BASE}/auth/${register ? "register" : "login"}?next=${encodeURIComponent(next)}${hint}${lang === "tr" ? "" : `&lang=${lang}`}`
}

/** Giriş ekranı (e-posta adımı): kurum e-postayla bulunur (YT1). */
export function loginPageHref(next = "/") {
  return next === "/" ? "/login" : `/login?next=${encodeURIComponent(next)}`
}

/** Yalnızca uygulama içi yol: "/..." ama "//alan" değil (açık yönlendirme olmasın). */
export function safeNext(next: unknown): string {
  return typeof next === "string" && next.startsWith("/") && !next.startsWith("//") && !next.startsWith("/\\")
    ? next
    : "/"
}
