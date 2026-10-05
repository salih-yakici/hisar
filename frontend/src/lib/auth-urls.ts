/** Kimlik adresleri — veri çekmez, yalnızca URL üretir. */
import { currentLanguage } from "@/lib/i18n"

export const API_BASE = "/api"

/** Keycloak girişine tam sayfa yönlendirme; dönüşte aynı yere gelinir. Giriş sayfası seçili dilde (ADR-023). */
export function loginUrl(next: string = window.location.pathname + window.location.search, register = false) {
  const lang = currentLanguage()
  return `${API_BASE}/auth/${register ? "register" : "login"}?next=${encodeURIComponent(next)}${lang === "tr" ? "" : `&lang=${lang}`}`
}

/** Yalnızca uygulama içi yol: "/..." ama "//alan" değil (açık yönlendirme olmasın). */
export function safeNext(next: unknown): string {
  return typeof next === "string" && next.startsWith("/") && !next.startsWith("//") && !next.startsWith("/\\")
    ? next
    : "/"
}
