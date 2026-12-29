import { useTranslation } from "react-i18next"

import { InlineError } from "@/components/shared/inline-error"
import { Button } from "@/components/ui/button"
import { toneOf, REVIEW, type SetupValues } from "./draft"
import { StepActions, StepHead, type StepProps } from "./setup-parts"

export function StepReview({
  form,
  onBack,
  values,
  initialStyle,
  hasLogo,
  documentCount,
  pending,
  onEdit,
}: StepProps & {
  values: SetupValues
  /** Kurumun bugünkü talimatı: üslup buysa "Varsayılan" */
  initialStyle: string
  hasLogo: boolean
  documentCount: number
  pending: "documents" | "saving" | null
  onEdit: (step: number) => void
}) {
  const { t } = useTranslation()
  const tone = toneOf(values.style)
  const rows = [
    { label: t("Kimlik"), value: values.identity },
    {
      label: t("Üslup"),
      value: tone ? t(tone.label) : values.style.trim() === initialStyle.trim() ? t("Varsayılan") : t("Kendi metnin"),
    },
    {
      label: t("Görünüm", { context: "step" }),
      value: values.avatar
        ? hasLogo
          ? t("Simge ve kurum logosu")
          : t("Simge seçildi")
        : hasLogo
          ? t("Kurum logosu")
          : t("Varsayılan"),
    },
    {
      label: t("Belgeler"),
      value: documentCount ? t("{{count}} belge", { count: documentCount }) : t("Henüz yok"),
    },
  ]
  return (
    <>
      <StepHead
        step={REVIEW}
        title={t("{{name}} hazır", { name: values.name.trim() })}
        lead={t("Bir kez gözden geçir. Hepsini sonra Ayarlar'dan değiştirebilirsin.")}
      />
      <ul className="setup-rows">
        {rows.map((row, n) => (
          <li key={row.label}>
            <div className="min-w-0 flex-1">
              <span className="block text-label text-(--text-subtle)">{row.label}</span>
              <span className="wrap-anywhere">{row.value}</span>
            </div>
            <Button
              type="button"
              variant="ghost"
              className="text-(--lp-label)"
              disabled={pending !== null}
              aria-label={t("{{step}} adımını düzenle", { step: row.label })}
              onClick={() => onEdit(n)}
            >
              {t("Düzenle")}
            </Button>
          </li>
        ))}
      </ul>
      <InlineError>{form.formState.errors.root?.message}</InlineError>
      <StepActions
        next={
          pending === "documents"
            ? t("Belgeler yükleniyor…")
            : pending === "saving"
              ? t("Kaydediliyor…")
              : t("Kurulumu bitir")
        }
        disabled={pending !== null}
        onBack={onBack}
      />
    </>
  )
}
