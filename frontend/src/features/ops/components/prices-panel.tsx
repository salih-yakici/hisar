import { useState } from "react"
import { zodResolver } from "@hookform/resolvers/zod"
import { HistoryIcon, PencilIcon } from "lucide-react"
import { useForm } from "react-hook-form"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { FormField } from "@/components/shared/form-field"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Textarea } from "@/components/ui/textarea"
import { useFormatSpend } from "@/lib/currency-provider"
import { formatDateTime } from "@/lib/format"
import { enumMap } from "@/lib/enum-map"
import { k } from "@/lib/i18n"
import { modelKindValues } from "@/lib/ops-api-types.gen"
import { usePriceHistory, usePrices, useUpdatePrice } from "../hooks"
import { priceSchema, toPriceBody, type PriceInput } from "../schemas"
import type { OpsModelPrice } from "../types"
import { InlineError } from "@/components/shared/inline-error"

export const KIND = enumMap(modelKindValues)<string>({
  chat: k("Sohbet"),
  embedding: k("Gömme"),
  rerank: k("Yeniden sıralama"),
  transcription: k("Konuşmadan yazıya"),
  speech: k("Yazıdan sese"),
})
/** Ses modellerinde tek fiyat (ADR-088): transkripsiyon dakika, seslendirme 1M karakter; çıktı fiyatı yok. */
const AUDIO_UNIT: Record<string, string> = { transcription: k("1 dakika ses"), speech: k("1M karakter") }

/** Kurum modellerinin liste fiyatı (ADR-030 eki). Kurumun ödediği = liste × kurum çarpanı (Kurumlar › kurum). */
export function PricesPanel() {
  const { t } = useTranslation()
  const prices = usePrices()
  const [editing, setEditing] = useState<OpsModelPrice | null>(null)
  const [history, setHistory] = useState<OpsModelPrice | null>(null)

  if (prices.isPending) return <LoadingSkeleton rows={4} />
  if (prices.isError) return <ErrorState error={prices.error} onRetry={() => prices.refetch()} />
  if (prices.data.models.length === 0)
    return (
      <EmptyState
        description={t("Fiyatlanan model yok. models.toml'da customer = true olan modeller burada görünür.")}
      />
    )

  return (
    <>
      <ul className="grid gap-4 lg:grid-cols-2">
        {prices.data.models.map((m) => (
          <PriceCard key={m.model} price={m} onEdit={() => setEditing(m)} onHistory={() => setHistory(m)} />
        ))}
      </ul>
      {editing && <PriceDialog price={editing} onClose={() => setEditing(null)} />}
      {history && <HistoryDialog price={history} onClose={() => setHistory(null)} />}
    </>
  )
}

function PriceCard({ price, onEdit, onHistory }: { price: OpsModelPrice; onEdit: () => void; onHistory: () => void }) {
  const { t } = useTranslation()
  const formatSpend = useFormatSpend()
  const change = price.last_change
  const unit = AUDIO_UNIT[price.kind]
  return (
    <li className="flex flex-col gap-4 rounded-xl border bg-card p-5 shadow-xs">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="flex min-w-0 flex-col gap-1">
          <h2 className="truncate font-mono text-card-title font-semibold" translate="no">
            {price.model}
          </h2>
          {price.aliases.length > 0 && (
            <p className="text-xs text-muted-foreground">
              {t("Aynı fiyatla: {{names}}", { names: price.aliases.join(", ") })}
            </p>
          )}
        </div>
        <Badge variant="secondary">{t(KIND[price.kind])}</Badge>
      </div>
      <dl className="grid grid-cols-2 gap-3">
        {unit ? (
          <div className="flex flex-col gap-0.5">
            <dt className="text-xs text-muted-foreground">{t(unit)}</dt>
            <dd className="text-lg font-semibold tabular-nums">{formatSpend(price.price_in)}</dd>
          </div>
        ) : (
          <>
            <div className="flex flex-col gap-0.5">
              <dt className="text-xs text-muted-foreground">{t("Girdi · 1M token")}</dt>
              <dd className="text-lg font-semibold tabular-nums">{formatSpend(price.price_in)}</dd>
            </div>
            <div className="flex flex-col gap-0.5">
              <dt className="text-xs text-muted-foreground">{t("Çıktı · 1M token")}</dt>
              <dd className="text-lg font-semibold tabular-nums">{formatSpend(price.price_out)}</dd>
            </div>
          </>
        )}
      </dl>
      <p className="text-label text-muted-foreground">
        {change
          ? t("{{when}} · {{who}}: {{reason}}", {
              when: formatDateTime(change.changed_at),
              who: change.changed_by.replace(/^ops:/, ""),
              reason: change.reason,
            })
          : t("Başlangıç fiyatı (models.toml). Konsolda henüz değiştirilmedi.")}
      </p>
      <div className="flex flex-wrap gap-2">
        <Button size="sm" onClick={onEdit}>
          <PencilIcon aria-hidden />
          {t("Fiyatı değiştir")}
        </Button>
        <Button size="sm" variant="outline" onClick={onHistory} disabled={!change}>
          <HistoryIcon aria-hidden />
          {t("Geçmiş")}
        </Button>
      </div>
    </li>
  )
}

function PriceDialog({ price, onClose }: { price: OpsModelPrice; onClose: () => void }) {
  const { t } = useTranslation()
  const save = useUpdatePrice()
  const form = useForm<PriceInput>({
    resolver: zodResolver(priceSchema),
    defaultValues: { priceIn: String(price.price_in), priceOut: String(price.price_out), reason: "" },
  })
  const { errors } = form.formState
  const unit = AUDIO_UNIT[price.kind]
  const submit = form.handleSubmit((v) =>
    save.mutate(
      { model: price.model, body: toPriceBody(v) },
      {
        onSuccess: () => {
          toast.success(t("{{model}} fiyatı güncellendi; yeni çağrılar bu fiyatla hesaplanır.", { model: price.model }))
          onClose()
        },
      }
    )
  )
  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent>
        <form onSubmit={submit} className="flex flex-col gap-4" noValidate>
          <DialogHeader>
            <DialogTitle>{t("{{model}} liste fiyatı", { model: price.model })}</DialogTitle>
            <DialogDescription>
              {unit
                ? t(
                    "{{unit}} başına. Hemen geçerli olur; geçmiş harcama değişmez. Kurumlar kendi indirimleriyle görür.",
                    {
                      unit: t(unit),
                    }
                  )
                : t(
                    "1M token başına. Hemen geçerli olur; geçmiş harcama değişmez. Kurumlar kendi indirimleriyle görür."
                  )}
            </DialogDescription>
          </DialogHeader>
          <div className="grid gap-4 sm:grid-cols-2">
            <FormField
              id="price-input"
              label={unit ? t("Fiyat ({{unit}})", { unit: t(unit) }) : t("Girdi (1M token)")}
              error={errors.priceIn?.message}
            >
              {(aria) => <Input id="price-input" inputMode="decimal" {...aria} {...form.register("priceIn")} />}
            </FormField>
            {!unit && (
              <FormField id="price-output" label={t("Çıktı (1M token)")} error={errors.priceOut?.message}>
                {(aria) => <Input id="price-output" inputMode="decimal" {...aria} {...form.register("priceOut")} />}
              </FormField>
            )}
          </div>
          <FormField
            id="price-reason"
            label={t("Gerekçe")}
            error={errors.reason?.message}
            help={t("Geçmişte görünür, ör. “2027 fiyat listesi”.")}
          >
            {(aria) => <Textarea id="price-reason" rows={2} {...aria} {...form.register("reason")} />}
          </FormField>
          {save.isError && <InlineError error={save.error} />}
          <DialogFooter>
            <Button type="button" variant="outline" onClick={onClose}>
              {t("Vazgeç")}
            </Button>
            <Button type="submit" disabled={save.isPending}>
              {save.isPending ? t("Kaydediliyor…") : t("Kaydet")}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

function HistoryDialog({ price, onClose }: { price: OpsModelPrice; onClose: () => void }) {
  const { t } = useTranslation()
  const formatSpend = useFormatSpend()
  const history = usePriceHistory(price.model, true)
  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="max-h-(--dialog-max-height) overflow-y-auto">
        <DialogHeader>
          <DialogTitle>{t("{{model}} fiyat geçmişi", { model: price.model })}</DialogTitle>
          <DialogDescription>
            {t("Başlangıç (models.toml): girdi {{in}}, çıktı {{out}}.", {
              in: formatSpend(price.initial_in),
              out: formatSpend(price.initial_out),
            })}
          </DialogDescription>
        </DialogHeader>
        {history.isPending ? (
          <LoadingSkeleton rows={3} />
        ) : history.isError ? (
          <ErrorState error={history.error} onRetry={() => history.refetch()} />
        ) : (
          <ol className="flex flex-col divide-y">
            {history.data.map((h) => (
              <li key={`${h.changed_at}-${h.price_in}-${h.price_out}`} className="flex flex-col gap-1 py-3">
                <span className="text-sm font-medium tabular-nums">
                  {t("Girdi {{in}} · Çıktı {{out}}", { in: formatSpend(h.price_in), out: formatSpend(h.price_out) })}
                </span>
                <span className="text-label text-muted-foreground">
                  {formatDateTime(h.changed_at)} · {h.changed_by.replace(/^ops:/, "")}
                </span>
                <span className="text-label">{h.reason}</span>
              </li>
            ))}
          </ol>
        )}
      </DialogContent>
    </Dialog>
  )
}
