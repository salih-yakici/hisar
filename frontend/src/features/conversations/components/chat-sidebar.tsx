/** Sohbet ekranının geçmiş paneli: yeni sohbet, geçmişte arama ve kalan yüksekliği kullanan liste
 * (`ChatHistory`). "Kiminle" seçimi yazma kutusunun altında (`TargetPicker`, GDS). */
import type { ReactNode } from "react"
import { PlusIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { Button } from "@/components/ui/button"

export function ChatSidebar({
  onNew,
  canStartNew,
  history,
}: {
  onNew: () => void
  /** Açık sohbet varsa; yoksa düğme pasif (başlıktakiyle aynı kural, `ChatHeader`) */
  canStartNew: boolean
  /** Arama kutusu ve konuşmalar (`ChatHistory`) */
  history: ReactNode
}) {
  const { t } = useTranslation()
  return (
    <div className="flex min-h-0 flex-1 flex-col gap-3">
      <Button variant="outline" disabled={!canStartNew} onClick={onNew} className="justify-start">
        <PlusIcon aria-hidden /> {t("Yeni sohbet")}
      </Button>
      {history}
    </div>
  )
}
