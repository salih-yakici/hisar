/** Yarım formdan çıkarken soru (`useDiscardGuard`); panelin içinde çizilir. */
import { useRef } from "react"
import { useTranslation } from "react-i18next"

import { ConfirmDialog } from "@/components/shared/confirm-dialog"
import type { useDiscardGuard } from "@/features/mcp/hooks/use-discard-guard"

export function DiscardDialog({ guard }: { guard: ReturnType<typeof useDiscardGuard> }) {
  const { t } = useTranslation()
  const confirmed = useRef(false)
  return (
    <ConfirmDialog
      open={guard.asking}
      onOpenChange={guard.setAsking}
      title={t("Yazdıkların silinsin mi?")}
      description={t("Bu form kaydedilmedi. Çıkarsan yazdıkların kaybolur.")}
      cancelLabel={t("Kal")}
      confirmLabel={t("Sil ve çık")}
      pendingLabel={t("Sil ve çık")}
      onConfirm={(close) => {
        confirmed.current = true
        close()
      }}
      // Ayrılma soru kapandıktan sonra: açıkken odak kapanı dönülen satıra odak verdirmez
      onCloseAutoFocus={(e) => {
        if (!confirmed.current) return
        confirmed.current = false
        e.preventDefault()
        guard.proceed()
      }}
    />
  )
}
