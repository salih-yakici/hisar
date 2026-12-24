import { useTranslation } from "react-i18next"
import { cn } from "cn"

import { formatNumber } from "@/lib/format"

/** Metin alanının sayacı: "N / M karakter"; sınır aşılınca kaç karakter fazla olduğu da (metin kesilmez). Alan sayacı
 * `aria-describedby={id}` ile gösterir; aşım canlı bölgeyle duyurulur. */
export function CharCount({ id, length, max, over }: { id: string; length: number; max: number; over: boolean }) {
  const { t } = useTranslation()
  const values = { n: formatNumber(length), max: formatNumber(max) }
  return (
    <p
      id={id}
      className={cn("-mt-2 text-right text-xs tabular-nums", over ? "text-destructive" : "text-muted-foreground")}
    >
      {over
        ? t("Sınırı {{over}} karakter aştın · {{n}} / {{max}} karakter", {
            ...values,
            over: formatNumber(length - max),
          })
        : t("{{n}} / {{max}} karakter", values)}
      <span className="sr-only" aria-live="polite">
        {over ? t("Sınır aşıldı; kısaltmadan kaydedilemez.") : ""}
      </span>
    </p>
  )
}
