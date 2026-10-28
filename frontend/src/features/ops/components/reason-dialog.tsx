import { useState, type ReactNode } from "react"
import { useTranslation } from "react-i18next"

import {
  AlertDialog,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog"
import { Button } from "@/components/ui/button"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import { errorMessage } from "@/lib/errors"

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
  const invalid = trimmed.length < 3 || trimmed.length > 500
  return (
    <AlertDialog
      open={open}
      onOpenChange={(next) => {
        if (pending) return
        setOpen(next)
        if (!next) {
          setReason("")
          setTouched(false)
          onReset()
        }
      }}
    >
      <AlertDialogTrigger asChild>{trigger}</AlertDialogTrigger>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle className="break-words">{title}</AlertDialogTitle>
          <AlertDialogDescription>{description}</AlertDialogDescription>
        </AlertDialogHeader>
        <div className="flex flex-col gap-2">
          <Label htmlFor="ops-reason">{t("Gerekçe")}</Label>
          <Textarea
            id="ops-reason"
            value={reason}
            maxLength={500}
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
            {t("Denetim kaydına yazılır. En az 3 karakter.")}
          </p>
        </div>
        {error != null && (
          <p role="alert" className="text-sm text-destructive">
            {errorMessage(error)}
          </p>
        )}
        <AlertDialogFooter>
          <AlertDialogCancel disabled={pending}>{t("Vazgeç")}</AlertDialogCancel>
          <Button
            variant="destructive"
            disabled={pending}
            onClick={() => {
              setTouched(true)
              if (!invalid) onConfirm(trimmed, () => setOpen(false))
            }}
          >
            {pending ? pendingLabel : confirmLabel}
          </Button>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}
