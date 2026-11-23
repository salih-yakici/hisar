/**
 * Sağlık eşikleri (ürün sabiti, K2; docs/10 › Panel / Analitik). Analitik, operatör konsolu, Panel ve
 * `components/shared/assistant-health` aynı değerleri okur. Az örnekte oran gürültüdür: en az örnek altında ton yok.
 */

/** Hata oranı: üstü uyarı / kötü. */
export const ERROR_RATE = { warn: 0.05, bad: 0.15 } as const

/** "Bulamadım" oranı: üstü işaretlenir. */
export const NOT_FOUND_RATE = 0.4

/** Memnuniyet: en az iyi / uyarı. */
export const SATISFACTION = { good: 0.8, warn: 0.6 } as const

/** Aylık bütçe: kullanım bu oranı aşınca uyarı. */
export const BUDGET_WARN = 0.8

/** Kapasite kullanımı: uyarı / kritik. */
export const CAPACITY = { warn: 0.7, critical: 0.9 } as const

/** Sesli görüşme gecikmesi (p50) hedefi. */
export const LATENCY_P50_MS = 1500

/** En az örnek: oranın anlamlı olduğu çağrı ve oy sayısı. */
export const MIN_SAMPLE = { calls: 20, votes: 10 } as const

/** Görüşme kontrol listesinde madde başına uyum hedefi. */
export const CHECK_TARGET = 0.9

type HealthTone = "good" | "warn" | "bad"

/** Hata oranı tonu (sınır dahil değil: tam 0,05 iyi). */
export const errorRateTone = (rate: number): HealthTone =>
  rate > ERROR_RATE.bad ? "bad" : rate > ERROR_RATE.warn ? "warn" : "good"

/** Memnuniyet tonu (sınır dahil: tam 0,8 iyi). */
export const satisfactionTone = (rate: number): HealthTone =>
  rate >= SATISFACTION.good ? "good" : rate >= SATISFACTION.warn ? "warn" : "bad"

/** Kapasite tonu. */
export const capacityTone = (share: number): HealthTone =>
  share >= CAPACITY.critical ? "bad" : share >= CAPACITY.warn ? "warn" : "good"
