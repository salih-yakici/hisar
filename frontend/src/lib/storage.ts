/**
 * Tarayıcı depolamasının tek girişi (S8). Kalıcı (localStorage) tercihler `readLocal` / `writeLocal`
 * ile; sekme belleği taslakları `lib/session-state.ts` ile. Bütün anahtarlar `STORAGE_KEYS`'te, `hisar.<alan>.<ad>`
 * biçiminde ve İngilizce. Anahtar adı değişince tercih bir kez varsayılana döner; eski anahtarı okuyan ya da silen
 * geçiş kodu yazılmaz (DZ5, TL 2026-11-22).
 *
 * Depo gizli pencerede ya da engelli site verisinde hata fırlatabilir: okuma varsayılana düşer, yazma sessizce geçer.
 */
export const STORAGE_KEYS = {
  // kalıcı tercihler (localStorage)
  theme: "hisar.ui.theme",
  language: "hisar.ui.language",
  lastEmail: "hisar.auth.last-email",
  onboardingDismissed: "hisar.onboarding.dismissed", // + `.${tenantId}`
  // sekme belleği (sessionStorage; session-state oturum sahibi öneki ekler)
  catalogSearch: "hisar.catalog.search",
  catalogCategory: "hisar.catalog.category",
  assistantsSearch: "hisar.assistants.search",
  mcpSearch: "hisar.mcp.search",
  mcpCategory: "hisar.mcp.category",
  mcpHosting: "hisar.mcp.hosting",
  mcpState: "hisar.mcp.state",
  chatHistorySearch: "hisar.chat.history-search",
  chatHistoryOpen: "hisar.chat.history-open", // geçmiş paneli açık mı (GSA K1: sekmede, yeni oturumda kapalı)
  chatLast: "hisar.chat.last", // son asistan ve açık konuşma: yalnız kimlikler (SSD)
  chatDraft: "hisar.chat.draft", // + `.${runKey}`
  collectionsSearch: "hisar.collections.search",
  collectionConversation: "hisar.collection.conversation", // + `.${collectionId}`
  playgroundLast: "hisar.playground.last",
  playgroundSettings: "hisar.playground.settings", // + `.${assistantId}.${updatedAt}.<ayar>`
  wizardDraft: "hisar.wizard.draft", // + `.${template}`
  setupDraft: "hisar.setup.draft", // kurumun ilk kurulumu (IKK)
  setupLater: "hisar.setup.later", // kurulum hatırlatması bu oturumda gizli
} as const

export function readLocal(key: string): string | null {
  try {
    return localStorage.getItem(key)
  } catch {
    return null
  }
}

export function writeLocal(key: string, value: string): void {
  try {
    localStorage.setItem(key, value)
  } catch {
    // depo kapalı: tercih yalnızca bu oturumda geçerli
  }
}

/** Başka sekmede değişen kalıcı tercih olayı mı (`storage` olayı)? */
export const isLocalStorageEvent = (event: StorageEvent) => {
  try {
    return event.storageArea === localStorage
  } catch {
    return false
  }
}
