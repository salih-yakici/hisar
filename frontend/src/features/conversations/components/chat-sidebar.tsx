/** Sohbet ekranının geçmiş paneli: yeni sohbet, Projeler (KPA), geçmişte arama ve kalan yüksekliği kullanan liste
 * (`ChatHistory`). "Kiminle" seçimi yazma alanının alt çubuğunda (`TargetPicker`, GSA Kabul 1). */
import type { ReactNode } from "react"
import { PlusIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { Button } from "@/components/ui/button"

export function ChatSidebar({
  onNew,
  history,
  projects,
}: {
  onNew: () => void
  /** Arama kutusu ve konuşmalar (`ChatHistory`) */
  history: ReactNode
  /** "Projeler" bölümü (KPA); kurumda projeler kapalıysa yok */
  projects?: ReactNode
}) {
  const { t } = useTranslation()
  return (
    <div className="flex min-h-0 flex-1 flex-col gap-3">
      <Button variant="outline" onClick={onNew} className="justify-start">
        <PlusIcon aria-hidden /> {t("Yeni sohbet")}
      </Button>
      {projects}
      {history}
    </div>
  )
}
