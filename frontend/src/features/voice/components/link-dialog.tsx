import { useTranslation } from "react-i18next"

import { CopyButton } from "@/components/shared/copy-button"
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
import { formatDateTime } from "@/lib/format"
import { consentUrl } from "@/features/voice/api"
import type { ConsentLink } from "@/features/voice/types"

/** Rıza bağlantısı (SES S4a): bir kez gösterilir, yönetici ses sahibine kendisi iletir. */
export function LinkDialog({
  value,
  onClose,
}: {
  value: { name: string; link: ConsentLink } | null
  onClose: () => void
}) {
  const { t } = useTranslation()
  const url = value ? consentUrl(value.link.token) : ""
  return (
    <Dialog open={value !== null} onOpenChange={(open) => !open && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{t("Rıza bağlantısı: {{name}}", { name: value?.name ?? "" })}</DialogTitle>
          <DialogDescription>
            {t(
              "Bağlantıyı ses sahibine kendin ilet (e-posta, kurum içi mesaj). Bir kez gösterilir; kaybolursa yeni bağlantı oluştur, eskisi geçersiz olur."
            )}
          </DialogDescription>
        </DialogHeader>
        <div className="flex flex-col gap-2">
          <Input readOnly value={url} aria-label={t("Bağlantı")} translate="no" onFocus={(e) => e.target.select()} />
          {value && (
            <p className="text-xs text-muted-foreground">
              {t("{{date}} tarihine kadar geçerli, tek kullanımlık.", { date: formatDateTime(value.link.expires_at) })}
            </p>
          )}
        </div>
        <DialogFooter>
          <CopyButton value={url} label={t("Bağlantıyı kopyala")} />
          <Button variant="ghost" onClick={onClose}>
            {t("Kapat")}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
