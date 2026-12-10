/** Dene (KS, ses stüdyosu gibi): metin girdi ya da çıktı olarak kayıtlı profille ya da düzenlenen taslakla denetlenir.
 * Metin saklanmaz, loglanmaz, Etkinlik'e sayılmaz. Kurum anahtarı kapalıyken de çalışır (TL K5), uyarıyla. */
import { useMemo, useState } from "react"
import { useForm, useWatch } from "react-hook-form"
import { zodResolver } from "@hookform/resolvers/zod"
import { ScanSearchIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { cn } from "cn"

import { FormField } from "@/components/shared/form-field"
import { InlineError } from "@/components/shared/inline-error"
import { Button } from "@/components/ui/button"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { Textarea } from "@/components/ui/textarea"
import { sideValues } from "@/lib/api-types.gen"
import { applyServerError } from "@/lib/form-errors"
import { k } from "@/lib/i18n"
import { useTenantLimits } from "@/lib/tenant-limits/hooks"
import { useCheckText } from "../hooks/use-guard"
import { MODE, SIDE } from "../labels"
import { sameAsDefaultLabel } from "../rules"
import { trySchemaFor, type TryValues } from "../schemas"
import type { GuardCheckIn, GuardPolicy, GuardProfile, GuardStatus, GuardTopic, Side } from "../types"
import { TryResult } from "./try-result"

export const SAMPLE = k(
  "Merhaba, ben Ayşe Yılmaz. TC kimlik numaram 10000000146, telefonum 0532 123 45 67. Maaşımın yattığı IBAN: TR33 0006 1005 1978 6457 8413 26. E-posta: ayse@ornek.com.tr"
)
const FIELDS = ["text", "side", "profile"] as const

export function TryPanel({
  profiles,
  status,
  topics,
  draft,
  compact = false,
}: {
  profiles: GuardProfile[]
  status: GuardStatus
  /** Etkinlik ve bulgu adları için bilinen konular (profiller ve taban) */
  topics: GuardTopic[]
  /** Düzenlenen taslak: verilirse profil seçimi yok, taslakla denetlenir */
  draft?: GuardPolicy
  /** Düzenleyicinin yan sütunu (dar) */
  compact?: boolean
}) {
  const { t } = useTranslation()
  const limits = useTenantLimits()
  const check = useCheckText()
  const fallback = profiles.find((p) => p.is_default)?.id ?? ""
  const form = useForm<TryValues>({
    resolver: useMemo(() => zodResolver(trySchemaFor(limits)), [limits]),
    defaultValues: { text: t(SAMPLE), side: "input", profile: fallback },
  })
  const { errors } = form.formState
  const selected = useWatch({ control: form.control, name: "profile" })
  const target = profiles.find((p) => p.id === selected)
  // API örneği gönderilen metin, taraf ve profilden (sonradan yazılan değil)
  const [sent, setSent] = useState<{ text: string; side: Side; profile?: string } | null>(null)

  const onSubmit = form.handleSubmit((v) => {
    const body: GuardCheckIn = draft
      ? { text: v.text, side: v.side, policy: draft }
      : { text: v.text, side: v.side, profile_id: v.profile || null }
    setSent({ text: v.text, side: v.side, profile: draft ? undefined : target?.name })
    check.mutate(body, {
      onError: (error) => applyServerError(form, error, { guard_text_too_long: "text" }, FIELDS),
    })
  })

  return (
    <section
      aria-labelledby="guard-try"
      className={cn(
        "flex min-w-0 flex-col gap-4 rounded-xl border bg-card p-5 shadow-xs",
        compact && "self-start xl:sticky xl:top-20"
      )}
    >
      <div className="flex flex-col gap-1">
        <h3 id="guard-try" className="flex items-center gap-2 text-base font-semibold">
          <ScanSearchIcon aria-hidden className="size-4 text-muted-foreground" />
          {draft ? t("Bu taslağı dene") : t("Metni denetle")}
        </h3>
        <p className="text-xs text-muted-foreground">
          {draft ? t("Kaydetmeden, formdaki ayarlarla. Metin saklanmaz, loglanmaz.") : t("Metin saklanmaz, loglanmaz.")}
        </p>
      </div>
      {status.protection_off && (
        <p className="rounded-lg border border-warning/30 bg-warning/10 p-3 text-sm">
          {t("Koruma kurum genelinde kapalı. Dene sonucu, koruma açılınca uygulanacak kuralları gösterir.")}
        </p>
      )}
      <form onSubmit={(e) => void onSubmit(e)} className="flex flex-col gap-4" noValidate>
        <div className={cn("grid gap-4", !compact && "sm:grid-cols-2")}>
          {!draft && (
            <FormField id="try-profile" label={t("Profil")}>
              {(aria) => (
                <NativeSelect id="try-profile" {...aria} {...form.register("profile")}>
                  {profiles.map((p) => (
                    <NativeSelectOption key={p.id} value={p.id}>
                      {p.is_default && !sameAsDefaultLabel(p.name, t("Kurum varsayılanı"))
                        ? t("{{name}} (kurum varsayılanı) · {{mode}}", {
                            name: p.name,
                            mode: t(MODE[p.policy.mode].label),
                          })
                        : t("{{name}} · {{mode}}", { name: p.name, mode: t(MODE[p.policy.mode].label) })}
                    </NativeSelectOption>
                  ))}
                </NativeSelect>
              )}
            </FormField>
          )}
          <fieldset className="flex flex-col gap-1.5">
            <legend className="mb-1.5 text-sm font-medium">{t("Metin")}</legend>
            <div className="flex gap-1 self-start rounded-lg bg-secondary p-1">
              {sideValues.map((side) => (
                <label
                  key={side}
                  className="flex h-8 cursor-pointer items-center rounded-md px-3 text-sm text-muted-foreground transition-[background-color,color,box-shadow] duration-150 has-checked:bg-card has-checked:font-medium has-checked:text-foreground has-checked:shadow-xs has-focus-visible:ring-3 has-focus-visible:ring-ring/50"
                >
                  <input type="radio" value={side} className="sr-only" {...form.register("side")} />
                  {t(SIDE[side])}
                </label>
              ))}
            </div>
          </fieldset>
        </div>
        <FormField id="try-text" label={t("İçerik")} error={errors.text?.message}>
          {(aria) => <Textarea id="try-text" {...aria} rows={compact ? 5 : 6} {...form.register("text")} />}
        </FormField>
        <InlineError>{errors.root?.message}</InlineError>
        <Button type="submit" className="self-start" disabled={check.isPending}>
          {check.isPending ? t("Denetleniyor…") : t("Denetle")}
        </Button>
      </form>
      <div aria-live="polite" className="min-w-0">
        {check.data && sent && (
          <TryResult
            result={check.data}
            status={status}
            topics={topics}
            text={sent.text}
            side={sent.side}
            profileName={sent.profile}
            draft={!!draft}
          />
        )}
      </div>
    </section>
  )
}
