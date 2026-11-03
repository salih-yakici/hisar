/**
 * Sekme belleğinde (sessionStorage) tutulan küçük taslaklar: gönderilmemiş mesaj, kaydedilmemiş deneme ayarı, sihirbaz
 * formu. Sekme kapanınca gider, başka cihaza ya da sunucuya gitmez. Erişilemezse (gizli pencere, engelli depo) yalnızca
 * bellekte kalır; ekran yine çalışır.
 */
import { useEffect, useState } from "react"

const PREFIX = "hisar."

export function readSession<T>(key: string, fallback: T): T {
  try {
    const raw = sessionStorage.getItem(PREFIX + key)
    return raw === null ? fallback : (JSON.parse(raw) as T)
  } catch {
    return fallback
  }
}

export function writeSession(key: string, value: unknown): void {
  try {
    if (value === undefined) sessionStorage.removeItem(PREFIX + key)
    else sessionStorage.setItem(PREFIX + key, JSON.stringify(value))
  } catch {
    // depo yok ya da dolu: taslak yalnızca bu ekranda kalır
  }
}

export function clearSession(key: string): void {
  writeSession(key, undefined)
}

/** useState gibi; `key` verilirse değer sekme belleğinde de tutulur (anahtar değişirse o anahtarın değeri okunur). */
export function useSessionState<T>(key: string | undefined, initial: T) {
  const [value, setValue] = useState<T>(() => (key ? readSession(key, initial) : initial))
  useEffect(() => {
    if (key) writeSession(key, value)
  }, [key, value])
  return [value, setValue] as const
}
