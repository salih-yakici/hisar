/** Sohbet ekranının geçmiş paneli: yeni sohbet, geçmişte arama ve kalan yüksekliği kullanan liste. "Kiminle" seçimi
 * yazma alanının alt çubuğunda (`TargetPicker`, GSA Kabul 1). */
import type { ReactNode } from "react"
import { PlusIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"

export function ChatSidebar({
  onNew,
  history,
  search,
}: {
  onNew: () => void
  history: ReactNode
  /** Geçmişte arama (başlık ve hedef adı) */
  search?: { value: string; onChange: (value: string) => void }
}) {
  const { t } = useTranslation()
  return (
    <div className="flex min-h-0 flex-1 flex-col gap-3">
      <Button variant="outline" onClick={onNew} className="justify-start">
        <PlusIcon aria-hidden /> {t("Yeni sohbet")}
      </Button>
      {search && (
        <Input
          type="search"
          value={search.value}
          onChange={(e) => search.onChange(e.target.value)}
          placeholder={t("Geçmişte ara…")}
          aria-label={t("Sohbet geçmişinde ara")}
          maxLength={100}
          className="h-8 text-label"
        />
      )}
      <div className="-mx-1 min-h-0 flex-1 overflow-y-auto border-t px-1 pt-3">{history}</div>
    </div>
  )
}
