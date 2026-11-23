/**
 * Sorgu ve arayüz zamanlaması (S7: süre sayı değişmezi değil adlı sabit). Yoklama: süren iş `active` (2 sn), koşu ve
 * işlenen kayıt `running` (5 sn), bekleyen onay ve canlı pano `slow` (30 sn). Tazelik: varsayılan `base` (30 sn,
 * `app/query-client.ts`), kısa `short` (1 dk), katalog `catalog` (5 dk, sürümle değişir), değişmeyen `immutable`.
 */
export const SECOND_MS = 1_000
const MINUTE_MS = 60 * SECOND_MS
export const DAY_MS = 24 * 60 * MINUTE_MS

export const POLL = { active: 2 * SECOND_MS, running: 5 * SECOND_MS, slow: 30 * SECOND_MS } as const

export const STALE = { base: 30 * SECOND_MS, short: MINUTE_MS, catalog: 5 * MINUTE_MS, immutable: Infinity } as const
