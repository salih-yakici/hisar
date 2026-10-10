import { Link, createFileRoute } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"

import { PageHeader } from "@/components/shared/page-header"
import { Button } from "@/components/ui/button"
import { AssistantsList } from "@/features/assistants/components/assistants-list"
import { useMe } from "@/features/auth/hooks/use-me"
import { AgentInstructionsSettings } from "@/features/tenant/components/agent-instructions-settings"
import { PublishRulesSettings } from "@/features/tenant/components/publish-rules-settings"
import { GeneralAssistantSettings } from "@/features/tenant/components/general-assistant-settings"
import { useDocumentTitle } from "@/hooks/use-document-title"

export const Route = createFileRoute("/_app/asistanlar/")({
  component: AssistantsPage,
})

function AssistantsPage() {
  const { t } = useTranslation()
  useDocumentTitle(t("Asistanlar"))
  const me = useMe()
  const canManage = me.role === "owner" || me.role === "admin" // arayüz kolaylığı; backend denetler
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
              <Button asChild variant="outline">
                <Link to="/asistanlar/katalog">{t("Katalog")}</Link>
              </Button>
              <Button asChild>
                <Link to="/asistanlar/yeni">{t("Yeni asistan")}</Link>
              </Button>
            </>
          ) : undefined
        }
      />
      {canManage && (
        <div className="grid gap-4 xl:grid-cols-2">
          <AgentInstructionsSettings />
          <PublishRulesSettings />
          <GeneralAssistantSettings />
        </div>
      )}
      <AssistantsList canManage={canManage} />
    </div>
  )
}
