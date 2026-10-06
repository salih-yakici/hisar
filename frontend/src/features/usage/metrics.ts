/** Kullanım sayılarının biçimi ve dönem karşılaştırması (saf, testli). Biçim seçili dilde. */
import { numberFormat } from "@/lib/format"
import { translate } from "@/lib/i18n"

export const formatCompact = (n: number) =>
  Math.abs(n) < 10_000
    ? numberFormat().format(n)
    : numberFormat({ notation: "compact", maximumFractionDigits: 1 }).format(n)

/** Önceki döneme göre değişim yüzdesi; önceki 0 ise null (sonsuz artış yerine "yeni"). */
export function percentChange(current: number, previous: number): number | null {
  if (previous === 0) return current === 0 ? 0 : null
  return Math.round(((current - previous) / previous) * 100)
}

export function formatChange(change: number | null): string {
  if (change === null) return translate("yeni")
  return `${change > 0 ? "+" : ""}${change}%`
}

/** Model grubu olmayan çağrılar (MCP aracı, başarısız istek) sunucudan boş adla gelir (docs/03 › Kullanım). */
export const OTHER_MODEL_KEY = "_diger"
export const modelKey = (name: string) => name || OTHER_MODEL_KEY
