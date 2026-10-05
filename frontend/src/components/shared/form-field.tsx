import type { ReactNode } from "react"
import { useTranslation } from "react-i18next"

import { Label } from "@/components/ui/label"

type FieldAria = { "aria-invalid": boolean; "aria-describedby"?: string }

/**
 * Etiket + kontrol + yardım/hata satırı. Kontrol render-prop ile gelir; aria bağları
 * (aria-invalid, aria-describedby) her formda elle yazılmaz. Hata metni çeviri anahtarıdır (şema mesajları
 * k ile işaretli); anahtar değilse olduğu gibi görünür.
 */
export function FormField({
  id,
  label,
  error,
  help,
  children,
}: {
  id: string
  label: string
  error?: string
  help?: ReactNode
  children: (aria: FieldAria) => ReactNode
}) {
  const { t } = useTranslation()
  const describedBy = [help && `${id}-yardim`, error && `${id}-hata`].filter(Boolean).join(" ") || undefined
  return (
    <div className="flex flex-col gap-1.5">
      <Label htmlFor={id}>{label}</Label>
      {children({ "aria-invalid": !!error, "aria-describedby": describedBy })}
      {help && !error && (
        <p id={`${id}-yardim`} className="text-xs text-muted-foreground">
          {help}
        </p>
      )}
      {error && (
        <p id={`${id}-hata`} className="text-xs text-destructive">
          {t(error)}
        </p>
      )}
    </div>
  )
}
