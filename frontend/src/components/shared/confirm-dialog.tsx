import { useState, type ReactNode } from "react"
import { useTranslation } from "react-i18next"

import { InlineError } from "@/components/shared/inline-error"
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
import { useFocusReturn } from "@/hooks/use-focus-return"

/** Onayın izlediği istek: TanStack Query mutasyonunun bu alt kümesi. */
interface ConfirmMutation {
  isPending: boolean
  error: unknown
  reset: () => void
}

/**
 * Onay diyaloğu (docs/10 › Tasarım kuralları; S5: `ui/alert-dialog` yalnızca burada). Radix `AlertDialog` bileşimi:
 * istek sürerken Esc ve Vazgeç kapatmaz (dış tıklama zaten kapatmaz), hata diyalogda `InlineError` ile görünür,
 * kapanınca mutasyon sıfırlanır. `onConfirm(close)`: istek başarıyla bitince `close()` çağrılır; ya da söz döner,
 * söz bitince diyalog kapanır, reddedilirse hata gösterilir (`mutation` yoksa bekleme ve hata burada tutulur).
 * `open` / `onOpenChange` verilirse denetimli, yoksa `trigger` ile kendi durumunu tutar.
 */
export function ConfirmDialog({
  title,
  description,
  confirmLabel,
  pendingLabel,
  mutation,
  onConfirm,
  trigger,
  open: controlledOpen,
  onOpenChange,
  destructive = true,
  confirmDisabled = false,
  hideConfirm = false,
  showError = true,
  cancelLabel,
  children,
  onCloseAutoFocus,
}: {
  title: ReactNode
  description?: ReactNode
  confirmLabel: ReactNode
  pendingLabel: ReactNode
  mutation?: ConfirmMutation
  onConfirm: (close: () => void) => void | Promise<unknown>
  trigger?: ReactNode
  open?: boolean
  onOpenChange?: (open: boolean) => void
  destructive?: boolean
  confirmDisabled?: boolean
  /** Onay düğmesi yok (yalnızca bilgi ve Kapat; işlem yapılamıyor) */
  hideConfirm?: boolean
  /** false: hata çağıranın gövdesinde kendine özgü gösteriliyor */
  showError?: boolean
  cancelLabel?: ReactNode
  /** Açıklamanın altındaki ek içerik (gerekçe alanı, liste …) */
  children?: ReactNode
  /** Kapanınca odak açan öğeye döner; açan düğme işlemle kalkıyorsa çağıran `preventDefault` ile odağı kendisi verir */
  onCloseAutoFocus?: (e: Event) => void
}) {
  const { t } = useTranslation()
  const focus = useFocusReturn()
  const [ownOpen, setOwnOpen] = useState(false)
  const [run, setRun] = useState<{ pending: boolean; error: unknown }>({ pending: false, error: null })
  const open = controlledOpen ?? ownOpen
  const pending = mutation?.isPending ?? run.pending
  const error = mutation ? mutation.error : run.error
  const change = (next: boolean) => {
    if (controlledOpen === undefined) setOwnOpen(next)
    onOpenChange?.(next)
    if (!next) {
      mutation?.reset()
      setRun({ pending: false, error: null })
    }
  }
  const confirm = () => {
    const result = onConfirm(() => change(false))
    if (!(result instanceof Promise)) return
    setRun({ pending: true, error: null })
    result.then(
      () => change(false),
      (e: unknown) => setRun({ pending: false, error: e })
    )
  }
  return (
    <AlertDialog open={open} onOpenChange={(next) => !pending && change(next)}>
      {trigger && <AlertDialogTrigger asChild>{trigger}</AlertDialogTrigger>}
      <AlertDialogContent
        // `trigger` varsa odağı Radix döndürür
        onOpenAutoFocus={trigger ? undefined : focus.onOpenAutoFocus}
        onCloseAutoFocus={(e) => {
          onCloseAutoFocus?.(e)
          if (!trigger) focus.onCloseAutoFocus(e)
        }}
      >
        <AlertDialogHeader>
          <AlertDialogTitle className="break-words">{title}</AlertDialogTitle>
          {description && (
            <AlertDialogDescription asChild>
              <div className="flex flex-col gap-2">{description}</div>
            </AlertDialogDescription>
          )}
        </AlertDialogHeader>
        {children}
        {showError && <InlineError error={error} />}
        <AlertDialogFooter>
          <AlertDialogCancel disabled={pending}>{cancelLabel ?? t("Vazgeç")}</AlertDialogCancel>
          {/* AlertDialogAction tıklamada kapanır; istek bitmeden kapanmasın diye düz buton */}
          {!hideConfirm && (
            <Button
              variant={destructive ? "destructive" : "default"}
              onClick={confirm}
              disabled={pending || confirmDisabled}
            >
              {pending ? pendingLabel : confirmLabel}
            </Button>
          )}
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}
