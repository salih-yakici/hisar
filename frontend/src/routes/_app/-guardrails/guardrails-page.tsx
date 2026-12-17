import { useEffect } from "react"
import { getRouteApi, useLocation } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"
import { z } from "zod"

import { PageHeader } from "@/components/shared/page-header"
import { Button } from "@/components/ui/button"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { useAssistants } from "@/features/assistants/hooks/use-assistants"
import { useMe } from "@/features/auth/hooks/use-me"
import { ACTIVITY_DAYS, ActivityPanel, type ActivityDays } from "@/features/guardrails/components/activity-panel"
import { FloorPanel } from "@/features/guardrails/components/floor-panel"
import { GuardStatusStrip } from "@/features/guardrails/components/guard-status-strip"
import { ProfilesPanel } from "@/features/guardrails/components/profiles-panel"
import { TryTab } from "@/features/guardrails/components/try-tab"
import { useGuardProfiles } from "@/features/guardrails/hooks/use-guard"
import { SandboxDomainsPanel } from "@/features/sandbox/components/sandbox-domains-panel"
import { WebSearchPanel } from "@/features/web-search/components/web-search-panel"
import { can } from "@/lib/permissions"
import { profileUsage } from "./profile-usage"

const route = getRouteApi("/_app/guardrails")
const TABS = ["profiles", "floor", "try", "activity"] as const
type Tab = (typeof TABS)[number]
const isTab = (v: string): v is Tab => TABS.some((x) => x === v)

export const searchSchema = z.object({
  tab: z.enum(TABS).optional().catch(undefined),
  profile: z.string().max(64).optional().catch(undefined),
  days: z.literal(ACTIVITY_DAYS).optional().catch(undefined),
})

/** Koruma (ana menü, KS): profiller, kurum tabanı, Dene ve Etkinlik; altında internet erişimi (yalnızca yönetici) ve
 * internette arama (WA; asistanları gören okur, `harness.tasks.limits` değiştirir).
 * Üye salt okunur görür; Dene profil düzenleyene. Yetki backend'de. Eski Ayarlar › Güvenlik adresi buraya yönlenir. */
export function GuardrailsPage() {
  const { t } = useTranslation()
  const me = useMe()
  const manager = can(me, "platform.guardrails.manage")
  const canEditFloor = can(me, "platform.guardrails.floor")
  const search = route.useSearch()
  const navigate = route.useNavigate()
  const hash = useLocation({ select: (l) => l.hash })
  const tab: Tab = search.tab === "try" && !manager ? "profiles" : (search.tab ?? "profiles")
  const days: ActivityDays = search.days ?? 7
  const go = (next: Partial<z.infer<typeof searchSchema>>) =>
    void navigate({ search: (cur) => ({ ...cur, ...next }), replace: true, resetScroll: false })

  // Kullanan asistan sayısı (rota katmanında birleşir): asistan listesini görebilene
  const canSeeAssistants = can(me, "studio.assistants.view")
  const assistants = useAssistants(canSeeAssistants)
  const profiles = useGuardProfiles()
  const usage =
    canSeeAssistants && assistants.data && profiles.data
      ? profileUsage(assistants.data, profiles.data.find((p) => p.is_default)?.id)
      : undefined

  useEffect(() => {
    if (!hash) return
    const frame = requestAnimationFrame(() => {
      const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches
      document.getElementById(hash)?.scrollIntoView({ block: "start", behavior: reduce ? "auto" : "smooth" })
    })
    return () => cancelAnimationFrame(frame)
  }, [hash])

  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title={t("Koruma")}
        description={t(
          "Kişisel veri maskeleme ve içerik denetimi. Asistanlar, sohbet, ses ve API aynı kuralları kullanır."
        )}
      />
      <GuardStatusStrip canEdit={canEditFloor} />
      <section id="guard-rules" aria-label={t("Koruma kuralları")} className="flex scroll-mt-20 flex-col gap-4">
        <Tabs value={tab} onValueChange={(v) => isTab(v) && go({ tab: v, profile: undefined })}>
          <TabsList className="max-w-full overflow-x-auto">
            <TabsTrigger value="profiles">{t("Profiller")}</TabsTrigger>
            <TabsTrigger value="floor">{t("Taban")}</TabsTrigger>
            {manager && <TabsTrigger value="try">{t("Dene")}</TabsTrigger>}
            <TabsTrigger value="activity">{t("Etkinlik")}</TabsTrigger>
          </TabsList>
          <TabsContent value="profiles" className="pt-2">
            <ProfilesPanel
              editing={search.profile}
              onEdit={(profile) => go({ profile })}
              usage={usage}
              canManage={manager}
            />
          </TabsContent>
          <TabsContent value="floor" className="pt-2">
            <FloorPanel canEdit={canEditFloor} />
          </TabsContent>
          {manager && (
            <TabsContent value="try" className="pt-2">
              <TryTab />
            </TabsContent>
          )}
          <TabsContent value="activity" className="pt-2">
            <ActivityPanel
              days={days}
              onDays={(d) => go({ days: d })}
              emptyAction={
                <Button variant="outline" onClick={() => go({ tab: "profiles" })}>
                  {t("Profillere git")}
                </Button>
              }
            />
          </TabsContent>
        </Tabs>
      </section>
      {manager && <SandboxDomainsPanel />}
      {canSeeAssistants && (
        <WebSearchPanel canEdit={can(me, "harness.tasks.limits")} installed={me.features?.web_search ?? false} />
      )}
    </div>
  )
}
