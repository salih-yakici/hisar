import { Link, createFileRoute, useNavigate } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"
import { cn } from "cn"
import { z } from "zod"

import { PageHeader } from "@/components/shared/page-header"
import { Button } from "@/components/ui/button"
import { AssistantsList } from "@/features/assistants/components/assistants-list"
import { useMe } from "@/features/auth/hooks/use-me"
import { AgentInstructionsSettings } from "@/features/tenant/components/agent-instructions-settings"
import { PublishRulesSettings } from "@/features/tenant/components/publish-rules-settings"
import { GeneralAssistantSettings } from "@/features/tenant/components/general-assistant-settings"
import { useDocumentTitle } from "@/hooks/use-document-title"

// Kurum geneli asistan ayarları ayrı sekmede (yalnızca owner/admin); bağlantı paylaşılabilsin diye URL'de
const searchSchema = z.object({ sekme: z.enum(["liste", "ayarlar"]).optional().catch(undefined) })

export const Route = createFileRoute("/_app/asistanlar/")({
  validateSearch: searchSchema,
  component: AssistantsPage,
})

function AssistantsPage() {
  const { t } = useTranslation()
  useDocumentTitle(t("Asistanlar"))
  const me = useMe()
  const canManage = me.role === "owner" || me.role === "admin" // arayüz kolaylığı; backend denetler
  const { sekme } = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  const tab = canManage && sekme === "ayarlar" ? "ayarlar" : "liste"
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
        <div role="tablist" aria-label={t("Asistanlar")} className="flex gap-1 self-start rounded-lg bg-secondary p-1">
          {(
            [
              ["liste", t("Asistanlar")],
              ["ayarlar", t("Asistan ayarları")],
            ] as const
          ).map(([value, label]) => (
            <button
              key={value}
              role="tab"
              type="button"
              aria-selected={tab === value}
              onClick={() => navigate({ search: { sekme: value === "liste" ? undefined : value }, replace: true })}
              className={cn(
                "h-9 rounded-md px-4 text-sm transition-[background-color,color,box-shadow] duration-150 outline-none focus-visible:ring-3 focus-visible:ring-ring/50",
                tab === value ? "bg-card font-medium shadow-xs" : "text-muted-foreground hover:text-foreground"
              )}
            >
              {label}
            </button>
          ))}
        </div>
      )}
      {tab === "ayarlar" ? (
        <div className="flex flex-col gap-4">
          <p className="max-w-3xl text-sm text-muted-foreground">
            {t(
              "Bu ayarlar kurumundaki bütün asistanlar için geçerli: her asistana eklenen kurum talimatı, yayın ve dört göz kuralları, sohbetteki genel asistan."
            )}
          </p>
          <div className="grid items-start gap-4 xl:grid-cols-2">
            <AgentInstructionsSettings />
            <PublishRulesSettings />
            <GeneralAssistantSettings />
          </div>
        </div>
      ) : (
        <AssistantsList canManage={canManage} />
      )}
    </div>
  )
}
