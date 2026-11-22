/**
 * Sekme belleğinde (sessionStorage) tutulan küçük taslaklar: gönderilmemiş mesaj, kaydedilmemiş deneme ayarı, sihirbaz
 * formu. Sekme kapanınca gider, başka cihaza ya da sunucuya gitmez. Erişilemezse (gizli pencere, engelli depo) yalnızca
 * bellekte kalır; ekran yine çalışır.
 *
 * Anahtarlar oturum sahibiyle önek alır (DZ3 B6): aynı sekmede başka kullanıcı giriş yaparsa (çıkış yapılmadan süresi
 * dolan oturum dahil) öncekinin taslağını okumaz; sahip değişince öncekinin taslakları silinir, çıkışta hepsi silinir.
 * Sahip bilinmiyorsa (`undefined`) değer yalnızca bellekte kalır.
 */
import { createContext, createElement, useContext, useEffect, useState } from "react"
import type { ReactNode } from "react"

const PREFIX = "hisar."
const OWNER_END = "/"

const ownerPrefix = (owner: string) => PREFIX + encodeURIComponent(owner) + OWNER_END

export function readSession<T>(key: string, fallback: T, owner: string | undefined): T {
  if (!owner) return fallback
  try {
    const raw = sessionStorage.getItem(ownerPrefix(owner) + key)
    return raw === null ? fallback : (JSON.parse(raw) as T)
  } catch {
    return fallback
  }
}

export function writeSession(key: string, value: unknown, owner: string | undefined): void {
  if (!owner) return
  try {
    if (value === undefined) sessionStorage.removeItem(ownerPrefix(owner) + key)
    else sessionStorage.setItem(ownerPrefix(owner) + key, JSON.stringify(value))
  } catch {
    // depo yok ya da dolu: taslak yalnızca bu ekranda kalır
  }
}

export function clearSession(key: string, owner: string | undefined): void {
  writeSession(key, undefined, owner)
}

/** `keep` sahibinin dışındaki bütün taslakları siler; `keep` yoksa hepsini (çıkış). */
function dropSessions(keep?: string): void {
  try {
    const own = keep ? ownerPrefix(keep) : undefined
    const doomed: string[] = []
    for (let i = 0; i < sessionStorage.length; i++) {
      const name = sessionStorage.key(i)
      if (name?.startsWith(PREFIX) && !(own && name.startsWith(own))) doomed.push(name)
    }
    doomed.forEach((name) => sessionStorage.removeItem(name))
  } catch {
    // depo yok: silinecek taslak da yok
  }
}

/** Çıkışta: bu sekmedeki bütün oturum taslakları silinir. */
export function clearAllSessions(): void {
  dropSessions()
}

const SessionOwnerContext = createContext<string | undefined>(undefined)

/** Oturumlu kabukta bir kez: taslakların sahibi; sahip değişince başka sahiplerin taslakları silinir. */
export function SessionOwnerProvider({ owner, children }: { owner: string | undefined; children: ReactNode }) {
  useEffect(() => {
    if (owner) dropSessions(owner)
  }, [owner])
  return createElement(SessionOwnerContext.Provider, { value: owner }, children)
}

export function useSessionOwner(): string | undefined {
  return useContext(SessionOwnerContext)
}

/** useState gibi; `key` verilirse değer sekme belleğinde de tutulur (anahtar değişirse o anahtarın değeri okunur). */
export function useSessionState<T>(key: string | undefined, initial: T) {
  const owner = useSessionOwner()
  const [value, setValue] = useState<T>(() => (key ? readSession(key, initial, owner) : initial))
  useEffect(() => {
    if (key) writeSession(key, value, owner)
  }, [key, value, owner])
  return [value, setValue] as const
}
