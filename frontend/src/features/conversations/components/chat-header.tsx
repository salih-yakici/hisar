/** Sohbet ekranının ve proje sayfasının başlık satırı: geniş ekranda panel kapalıyken "Geçmiş" ve "Yeni sohbet" (SBN),
 * dar ekranda geçmiş çekmecesi, konum (`ChatTitle`) ve dar ekranda "+" (yeni sohbet). */
import type { ReactNode, Ref } from "react"
import { HistoryIcon, PanelLeftOpenIcon, PlusIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { Button } from "@/components/ui/button"
import { SidePanel, SidePanelDescription, SidePanelHeader, SidePanelTitle } from "@/components/shared/side-panel"
import { useHistoryPrivacy } from "@/lib/tenant-limits/hooks"
import { ChatTitle, type Crumb } from "./chat-title"

/** Geçmiş paneli (geniş ekran) ve çekmecesi (dar ekran); hepsi birlikte verilir */
interface HistoryControls {
  /** Çekmecenin içeriği (`ChatSidebar`); geçmişi olmayan ekranda (proje sayfası) yok: düğme ve çekmece çizilmez */
  sidebar: ReactNode
  /** Geniş ekran geçmiş paneli açık mı; açıkken "Geçmiş" düğmesi yok */
  historyOpen: boolean
  onOpenHistory: () => void
  /** Panel kapanınca odağın döndüğü "Geçmiş" düğmesi */
  openButtonRef: Ref<HTMLButtonElement>
  drawerOpen: boolean
  onDrawerOpenChange: (open: boolean) => void
}

export function ChatHeader({
  sidebar,
  historyOpen,
  onOpenHistory,
  openButtonRef,
  drawerOpen,
  onDrawerOpenChange,
  crumbs,
  onNew,
  canStartNew,
}: (HistoryControls | { [K in keyof HistoryControls]?: undefined }) & {
  crumbs: Crumb[]
  /** "Yeni sohbet" (geniş ekran) ve "+" (dar ekran); projede aynı projede */
  onNew: () => void
  /** Açık sohbet varsa; yoksa iki düğme de pasif */
  canStartNew: boolean
}) {
  const { t } = useTranslation()
  const privacy = useHistoryPrivacy()
  return (
    <div className="flex items-center gap-2">
      {sidebar && !historyOpen && (
        <Button
          ref={openButtonRef}
          variant="outline"
          size="sm"
          className="hidden md:inline-flex"
          // Panel kapalıyken sayfada yok: aria-controls yalnızca açıkken (paneldeki kapat düğmesinde)
          aria-expanded={false}
          onClick={onOpenHistory}
        >
          <PanelLeftOpenIcon aria-hidden /> {t("Geçmiş")}
        </Button>
      )}
      {!historyOpen && (
        // Panel açıkken paneldeki "Yeni sohbet" var; dar ekranda başlıktaki "+"
        <Button variant="outline" size="sm" className="hidden md:inline-flex" disabled={!canStartNew} onClick={onNew}>
          <PlusIcon aria-hidden /> {t("Yeni sohbet")}
        </Button>
      )}
      {sidebar && (
        <SidePanel
          plain
          open={drawerOpen}
          onOpenChange={onDrawerOpenChange}
          side="left"
          className="flex w-full flex-col gap-0 sm:max-w-sm"
          trigger={
            <Button variant="outline" size="icon" className="size-11 md:hidden" aria-label={t("Geçmişi aç")}>
              <HistoryIcon aria-hidden />
            </Button>
          }
        >
          <SidePanelHeader>
            <SidePanelTitle>{t("Sohbetler")}</SidePanelTitle>
            <SidePanelDescription>{privacy}</SidePanelDescription>
          </SidePanelHeader>
          <div className="flex min-h-0 flex-1 flex-col px-4 pb-4">{sidebar}</div>
        </SidePanel>
      )}
      <ChatTitle crumbs={crumbs} />
      <Button
        variant="ghost"
        size="icon"
        className="size-11 md:hidden"
        aria-label={t("Yeni sohbet")}
        disabled={!canStartNew}
        onClick={onNew}
      >
        <PlusIcon aria-hidden />
      </Button>
    </div>
  )
}
