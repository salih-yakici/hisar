/** Asistan sağlığı ekranının ortak hücreleri: bağlam, hata kategorileri, memnuniyet (kart ve tablo aynı). */
import { useTranslation } from "react-i18next"

import { Badge } from "@/components/ui/badge"
import type { components } from "@/lib/api-types.gen"
import { formatCompact, formatPercent, numberFormat } from "@/lib/format"
import { k, translate } from "@/lib/i18n"

export type AssistantHealth = components["schemas"]["AssistantHealthOut"]

/** Hata kategorisi (ADR-031): müşterinin ne yapacağını söyleyen ad; "internal" bizim hatamız (referans kodu). */
const CATEGORIES: Record<string, string> = {
  limit: k("Bütçe ya da hız sınırı"),
  guard: k("Koruma kuralı"),
  context: k("Bağlam sınırı"),
  timeout: k("Zaman aşımı"),
  model: k("Model servisi"),
  search: k("Arama servisi"),
  internal: k("Bizim tarafımızda hata"),
}

export const categoryLabel = (c: string) => translate(CATEGORIES[c] ?? CATEGORIES.internal)
export const percent = (part: number, whole: number) => formatPercent(part, whole)
export const seconds = (ms: number) =>
  translate("{{n}} sn", { n: numberFormat({ maximumFractionDigits: 1 }).format(ms / 1000) })

/** Ortalama bağlam (token): uzun konuşma ve araç çıktıları KV cache'i doldurur (ADR-032); kırpılan geçmiş not. */
export function ContextCell({ row }: { row: AssistantHealth }) {
  const { t } = useTranslation()
  if (!row.avg_context_tokens) return <>—</>
  return (
    <span className="flex flex-col items-end">
      <span>{t("{{n}} token", { n: formatCompact(row.avg_context_tokens) })}</span>
      {row.windowed > 0 && (
        <span className="text-xs text-muted-foreground">
          {t("{{count}} konuşmada geçmiş kırpıldı", { count: row.windowed })}
        </span>
      )}
    </span>
  )
}

export function Categories({ row }: { row: AssistantHealth }) {
  const entries = Object.entries(row.errors_by_category)
  if (entries.length === 0) return null
  return (
    <span className="flex flex-wrap gap-1">
      {entries.map(([c, n]) => (
        <Badge key={c} variant="secondary" className="font-normal">
          {categoryLabel(c)}: {n}
        </Badge>
      ))}
    </span>
  )
}

/** Memnuniyet (ADR-036/038): 👍 / (👍 + 👎) ve geri bildirim sayısı; geri bildirim yoksa "—". */
export function SatisfactionCell({ row }: { row: AssistantHealth }) {
  const total = row.liked + row.disliked
  if (total === 0) return <span className="text-muted-foreground">—</span>
  return (
    <>
      {percent(row.liked, total)} <span className="text-xs text-muted-foreground">({total})</span>
    </>
  )
}
