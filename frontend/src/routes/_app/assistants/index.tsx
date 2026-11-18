import { Link, createFileRoute, redirect, useNavigate } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"
import { z } from "zod"

import { PageHeader } from "@/components/shared/page-header"
import { Button } from "@/components/ui/button"
import { AssistantsList } from "@/features/assistants/components/assistants-list"
import { useMe } from "@/features/auth/hooks/use-me"
import { useDocumentTitle } from "@/hooks/use-document-title"
import { can } from "@/lib/permissions"

// Eski "Asistan ayarları" sekmesi (?sekme=ayarlar) artık Ayarlar › Asistanlar'da (MA); bağlantılar çalışsın diye yönlenir
const searchSchema = z.object({
  tab: z.enum(["list", "settings"]).optional().catch(undefined),
  voice: z.boolean().optional().catch(undefined), // yalnızca ses kanalı açık asistanlar (SES S6)
})

export const Route = createFileRoute("/_app/assistants/")({
  validateSearch: searchSchema,
  beforeLoad: ({ search }) => {
    if (search.tab === "settings") throw redirect({ to: "/settings", search: { section: "assistants" }, replace: true })
  },
  component: AssistantsPage,
})

function AssistantsPage() {
  const { t } = useTranslation()
  useDocumentTitle(t("Asistanlar"))
  const me = useMe()
  const canManage = can(me, "studio.assistants.manage") // arayüz kolaylığı; backend denetler
  const { voice } = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title={t("Asistanlar")}
        description={t(
          "Dokümanlarına dayanarak cevap veren asistanların. Portaldan dene, uygulamandan API ile kullan."
        )}
        actions={
          canManage ? (
            <>
              <Button asChild variant="ghost">
                <Link to="/settings" search={{ section: "assistants" }}>
                  {t("Asistan ayarları")}
                </Link>
              </Button>
              <Button asChild variant="outline">
                <Link to="/assistants/catalog">{t("Katalog")}</Link>
              </Button>
              <Button asChild>
                <Link to="/assistants/new">{t("Yeni asistan")}</Link>
              </Button>
            </>
          ) : undefined
        }
      />
      <AssistantsList
        canManage={canManage}
        voiceOnly={!!voice}
        onVoiceOnly={(on) => void navigate({ search: (cur) => ({ ...cur, voice: on || undefined }), replace: true })}
      />
    </div>
  )
}
