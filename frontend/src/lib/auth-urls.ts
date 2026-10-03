/** Kimlik adresleri — veri çekmez, yalnızca URL üretir. */
export const API_BASE = "/api"

/** Keycloak girişine tam sayfa yönlendirme; dönüşte aynı yere gelinir. */
export function loginUrl(next: string = window.location.pathname + window.location.search, register = false) {
  return `${API_BASE}/auth/${register ? "register" : "login"}?next=${encodeURIComponent(next)}`
}

/** Yalnızca uygulama içi yol: "/..." ama "//alan" değil (açık yönlendirme olmasın). */
export function safeNext(next: unknown): string {
  return typeof next === "string" && next.startsWith("/") && !next.startsWith("//") && !next.startsWith("/\\")
    ? next
    : "/"
}
