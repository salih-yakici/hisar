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

import { isRecord } from "@/lib/lookup"

const PREFIX = "hisar."
const OWNER_END = "/"

const ownerPrefix = (owner: string) => PREFIX + encodeURIComponent(owner) + OWNER_END

/** Saklı değerin ayrıştırıcısı: depo tarayıcıdadır, okunan değer denetlenir; uymazsa `undefined` (varsayılana düşer). */
type SessionParse<T> = (raw: unknown) => T | undefined

/** Metin taslağı (arama kutusu, mesaj, seçili süzgeç). */
export const asString: SessionParse<string> = (raw) => (typeof raw === "string" ? raw : undefined)

/** Değer adı; JS tipi (dizi ve null ayrı) alan alan karşılaştırmak için. */
const kindOf = (v: unknown) => (v === null ? "null" : Array.isArray(v) ? "array" : typeof v)

/**
 * Saklı taslağı tabanın üstüne alan alan yazar (yarım ve henüz geçersiz taslak korunur): yalnızca tabanda olan ve JS
 * tipi tabandakiyle aynı alan alınır (tabanda boş alan her değeri alır); öteki alanlar tabandan gelir.
 */
export function draftOver<T extends object>(base: T, raw: unknown): T {
  if (!isRecord(raw)) return base
  const kinds = new Map(Object.entries(base).map(([k, v]) => [k, kindOf(v)]))
  const fields = Object.entries(raw).filter(([k, v]) => {
    const kind = kinds.get(k)
    return kind !== undefined && (kind === "null" || kind === "undefined" || kind === kindOf(v))
  })
  return Object.assign({}, base, Object.fromEntries(fields))
}

export function readSession<T>(key: string, fallback: T, owner: string | undefined, parse: SessionParse<T>): T {
  if (!owner) return fallback
  try {
    const raw = sessionStorage.getItem(ownerPrefix(owner) + key)
    return raw === null ? fallback : (parse(JSON.parse(raw)) ?? fallback)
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
export function useSessionState<T>(key: string | undefined, initial: T, parse: SessionParse<T>) {
  const owner = useSessionOwner()
  const [value, setValue] = useState<T>(() => (key ? readSession(key, initial, owner, parse) : initial))
  useEffect(() => {
    if (key) writeSession(key, value, owner)
  }, [key, value, owner])
  return [value, setValue] as const
}
