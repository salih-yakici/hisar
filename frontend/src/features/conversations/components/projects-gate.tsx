import type { ReactNode } from "react"
import { useTranslation } from "react-i18next"

import { GENERAL_VALUE } from "@/features/conversations/target"
import type { ChatSettings } from "@/features/conversations/types"
import { useProjectsEnabled } from "@/lib/tenant-limits/hooks"
import { GeneralOff, ProjectsOff } from "./project-parts"

/** Proje sayfalarının kapısı: kurumda projeler kapalıysa içerik yerine nedeni (genel sohbet kapalı ya da kısıt 0) ve
 * dönüş düğmesi; içerik çizilmediği için proje isteği de atılmaz. Kurum yüklendikten sonra çizilir (`useChatSetup`). */
export function ProjectsGate({
  settings: { generalEnabled, assistants },
  onChat,
  children,
}: {
  settings: ChatSettings
  /** Sohbet ekranına, verilen hedefle (`target.ts` değeri) */
  onChat: (value: string) => void
  children: ReactNode
}) {
  const { t } = useTranslation()
  const projectsOn = useProjectsEnabled()
  if (projectsOn) return children
  return (
    <>
      <h1 className="sr-only">{t("Projeler")}</h1>
      {generalEnabled ? (
        <ProjectsOff onBack={() => onChat(GENERAL_VALUE)} />
      ) : (
        // Genel sohbet kapalı: kurumun ilk asistanına (rota varsayılanı); asistan yoksa düğme yok
        <GeneralOff onBack={assistants[0] && (() => onChat(assistants[0].id))} />
      )}
    </>
  )
}
