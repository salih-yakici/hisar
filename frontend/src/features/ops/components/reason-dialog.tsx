import { useState, type ReactNode } from "react"
import { useTranslation } from "react-i18next"

import { ConfirmDialog } from "@/components/shared/confirm-dialog"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"

/** Gerekçe uzunluğu (denetim kaydı; backend ile aynı). */
const REASON_MIN = 3
const REASON_MAX = 500

/** Gerekçe isteyen geri dönüşü zor işlem (ret, askıya alma): gerekçe denetim kaydına yazılır (3–500 karakter). */
export function ReasonDialog({
  trigger,
  title,
  description,
  confirmLabel,
  pendingLabel,
  pending,
  error,
  onConfirm,
  onReset,
  placeholder,
}: {
  trigger: ReactNode
  title: string
  description: string
  confirmLabel: string
  pendingLabel: string
  pending: boolean
  error: unknown
  onConfirm: (reason: string, close: () => void) => void
  onReset: () => void
  placeholder?: string
}) {
  const { t } = useTranslation()
  const [open, setOpen] = useState(false)
  const [reason, setReason] = useState("")
  const [touched, setTouched] = useState(false)
  const trimmed = reason.trim()
  const invalid = trimmed.length < REASON_MIN || trimmed.length > REASON_MAX
  return (
    <ConfirmDialog
      open={open}
      onOpenChange={(next) => {
        setOpen(next)
        if (!next) {
          setReason("")
          setTouched(false)
        }
      }}
      title={title}
      description={description}
      confirmLabel={confirmLabel}
      pendingLabel={pendingLabel}
      mutation={{ isPending: pending, error, reset: onReset }}
      onConfirm={(close) => {
        setTouched(true)
        if (!invalid) onConfirm(trimmed, close)
      }}
      trigger={trigger}
    >
      <div className="flex flex-col gap-2">
        <Label htmlFor="ops-reason">{t("Gerekçe")}</Label>
        <Textarea
          id="ops-reason"
          value={reason}
          maxLength={REASON_MAX}
          onChange={(e) => setReason(e.target.value)}
          onBlur={() => setTouched(true)}
          aria-invalid={touched && invalid}
          aria-describedby="ops-reason-help"
          placeholder={placeholder ?? t("Örn. kurum doğrulanamadı")}
        />
        <p
          id="ops-reason-help"
          className={touched && invalid ? "text-sm text-destructive" : "text-sm text-muted-foreground"}
        >
          {t("Denetim kaydına yazılır. En az {{min}} karakter.", { min: REASON_MIN })}
        </p>
      </div>
    </ConfirmDialog>
  )
}
