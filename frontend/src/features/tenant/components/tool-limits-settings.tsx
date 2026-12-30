/** Araç kullanım sınırları (DYS, ADR-076 eki): bir cevapta toplam araç çağrısı ve aynı aracın çağrısı. Aralık, varsayılan
 * ve düzenleme izni sunucudan; aynı aracın sınırı toplamı geçecekse istek gitmeden satırda söylenir. */
import { WrenchIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LimitRow } from "@/components/shared/limit-row"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { formatNumber } from "@/lib/format"
import { k } from "@/lib/i18n"
import { lookup } from "@/lib/lookup"
import { useResetToolLimit, useToolLimits, useUpdateToolLimit } from "../hooks/use-tenant"
import type { ToolLimit } from "../types"

const TOTAL = "agent_tool_calls_per_run"
const PER_TOOL = "agent_calls_per_tool"
const TEXTS = {
  [TOTAL]: {
    label: k("Bir cevapta toplam araç çağrısı"),
    help: k("Sınır dolunca asistan elindekiyle cevap verir."),
  },
  [PER_TOOL]: {
    label: k("Aynı aracın bir cevapta çağrısı"),
    help: k(
      "Asistanın aynı aramayı ya da kodu tekrar tekrar denemesini durdurur. Kod çalıştıran ve çok sayfa okuyan işlerde yüksek tut."
    ),
  },
} as const

export function ToolLimitsSettings() {
  const { t } = useTranslation()
  const limits = useToolLimits()
  return (
    <section
      aria-labelledby="tool-limits-title"
      className="flex flex-col gap-4 rounded-xl border bg-card p-5 shadow-xs"
    >
      <div className="flex items-start gap-4">
        <span className="flex size-11 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
          <WrenchIcon aria-hidden className="size-5" />
        </span>
        <div className="flex min-w-0 flex-1 flex-col gap-0.5">
          <h2 id="tool-limits-title" className="text-base font-semibold">
            {t("Araç kullanım sınırları")}
          </h2>
          <p className="text-sm text-muted-foreground">
            {t(
              "Bir cevap hazırlanırken asistanın araçları kaç kez kullanabileceği. Kurumundaki bütün asistanlar için geçerli, bir sonraki mesajda etkili olur. Kurum sahibi platformun izin verdiği aralıkta değiştirir. Onayından sonra süren işte sayım yeniden başlar."
            )}
          </p>
        </div>
      </div>
      {limits.isPending ? (
        <LoadingSkeleton rows={2} />
      ) : limits.isError ? (
        <ErrorState error={limits.error} onRetry={() => void limits.refetch()} />
      ) : limits.data.length === 0 ? (
        <EmptyState description={t("Gösterilecek araç sınırı yok. Platform yöneticine sor.")} />
      ) : (
        <ul className="flex flex-col divide-y border-y">
          {limits.data.map((row) => (
            <ToolLimitRow key={row.key} row={row} rows={limits.data} />
          ))}
        </ul>
      )}
      <p className="text-sm text-muted-foreground">
        {t(
          "Her asistanın ayrıca kendi araç turu sınırı vardır (varsayılan 8). Hangisi önce dolarsa o geçerlidir. Değiştirmek için: Asistanı düzenle › Davranış › Araç turu sınırı."
        )}
      </p>
    </section>
  )
}

function ToolLimitRow({ row, rows }: { row: ToolLimit; rows: ToolLimit[] }) {
  const { t } = useTranslation()
  const save = useUpdateToolLimit()
  const reset = useResetToolLimit()
  const texts = lookup(TEXTS, row.key)
  const range = { min: formatNumber(row.min), max: formatNumber(row.max) }
  const check = (value: number) => {
    if (!Number.isInteger(value) || value < row.min || value > row.max)
      return t("{{min}} ile {{max}} arasında bir sayı yaz.", range)
    const after = (key: string) => (key === row.key ? value : (rows.find((r) => r.key === key)?.value ?? 0))
    const total = after(TOTAL)
    const perTool = after(PER_TOOL)
    if (total === 0 || perTool <= total) return null // 0 = sınırsız
    return row.key === PER_TOOL
      ? t("Toplam çağrı sınırından ({{limit}}) büyük olamaz; önce toplamı yükselt.", { limit: formatNumber(total) })
      : t("Aynı aracın sınırından ({{limit}}) küçük olamaz; önce aynı aracın sınırını düşür.", {
          limit: formatNumber(perTool),
        })
  }
  return (
    <LimitRow
      row={row}
      label={texts ? t(texts.label) : row.key}
      hint={
        <>
          {texts && <span className="block max-w-prose">{t(texts.help)}</span>}
          <span className="block">
            {t("aralık {{min}}–{{max}} · varsayılan {{default}}", { ...range, default: formatNumber(row.default) })}
          </span>
          {row.editable && (row.value < row.min || row.value > row.max) && (
            <span className="block max-w-prose">
              {t(
                "Bu değeri platform verdi. Değiştirirsen {{min}}–{{max}} arasında kalır; bu değere kendin dönemezsin.",
                range
              )}
            </span>
          )}
        </>
      }
      zeroText={t("Sınırsız")}
      check={check}
      save={save}
      reset={reset}
      className="py-4"
      inputClassName="w-28"
    />
  )
}
