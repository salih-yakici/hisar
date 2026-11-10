import { useId } from "react"
import { Link, createFileRoute, useNavigate } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"
import { ArrowLeftIcon } from "lucide-react"
import { z } from "zod"
import { EmptyState } from "@/components/shared/empty-state"
import { PageHeader } from "@/components/shared/page-header"
import { Button } from "@/components/ui/button"
import { Label } from "@/components/ui/label"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { useAssistants } from "@/features/assistants/hooks/use-assistants"
import { useMe } from "@/features/auth/hooks/use-me"
import { RangeTabs } from "@/features/analytics/components/range-tabs"
import { VoiceCallsCard } from "@/features/analytics/components/voice-calls-card"
import { RANGES } from "@/features/analytics/range"
import type { RangeKey } from "@/features/analytics/range"
import { useDocumentTitle } from "@/hooks/use-document-title"
import { AssistantView } from "./-analytics/assistant-view"
import { BUILTIN } from "@/features/analytics/components/format"
import { TenantView } from "@/features/analytics/components/tenant-view"

const searchSchema = z.object({
  range: z
    .enum(RANGES.map((r) => r.key) as [RangeKey, ...RangeKey[]])
    .optional()
    .catch(undefined),
  /** Asistan görünümü: slug (yerleşikler dahil); yoksa tüm kurum */
  assistant: z.string().max(80).optional().catch(undefined),
  tab: z.enum(["assistants", "keys", "models"]).optional().catch(undefined),
})
export const Route = createFileRoute("/_app/analytics")({
  validateSearch: searchSchema,
  component: AnalyticsPage,
})
/**
 * Analitik: tüm kurum (kümülatif) ya da üstteki seçiciyle tek asistan. Durum URL'de (dönem, görünüm, sekme):
 * bağlantı paylaşılabilir. Kurum yöneticisine; soru / cevap içeriği yok, yalnızca sayılar.
 */
function AnalyticsPage() {
  const { t } = useTranslation()
  useDocumentTitle(t("Analitik"))
  const me = useMe()
  const canManage = me.role === "owner" || me.role === "admin"
  const search = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  const range = search.range ?? "30d"
  const assistants = useAssistants()
  const pickerId = useId()
  // Sekme / görünüm değişince sayfa başa atlamaz (yalnızca adres güncellenir)
  const go = (next: Partial<z.infer<typeof searchSchema>>) =>
    void navigate({ search: (cur) => ({ ...cur, ...next }), replace: true, resetScroll: false })
  /** Kırılımdan / ısı haritasından asistan seçilince: görünüm başlığına yumuşakça gelinir (sayfa başına değil). */
  const openAssistant = (assistant: string) => {
    go({ assistant })
    requestAnimationFrame(() =>
      document.getElementById("analytics-view")?.scrollIntoView({
        behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth",
        block: "start",
      })
    )
  }

  if (!canManage) {
    return (
      <>
        <PageHeader title={t("Analitik")} />
        <EmptyState description={t("Kullanım ve harcama bilgisini kurum yöneticileri görür.")} />
      </>
    )
  }
  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title={t("Analitik")}
        description={t("Kurumunun yapay zekâ kullanımı, kalitesi ve memnuniyeti; tüm kurum ya da asistan asistan.")}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Button asChild variant="outline" size="sm">
              <Link to="/analytics/runs" search={search.assistant ? { assistant: search.assistant } : {}}>
                {t("Koşular")}
              </Link>
            </Button>
            <Button asChild variant="outline" size="sm">
              <Link
                to="/analytics/calls"
                search={{ range, ...(search.assistant ? { assistant: search.assistant } : {}) }}
              >
                {t("Sesli görüşmeler")}
              </Link>
            </Button>
            <RangeTabs value={range} onChange={(range) => go({ range })} />
          </div>
        }
      />
      <div id="analytics-view" className="flex scroll-mt-20 flex-wrap items-end gap-3">
        <div className="flex min-w-0 flex-col gap-1.5 sm:w-80">
          <Label htmlFor={pickerId} className="text-[13px] text-muted-foreground">
            {t("Görünüm")}
          </Label>
          <NativeSelect
            id={pickerId}
            value={search.assistant ?? ""}
            onChange={(e) => go({ assistant: e.target.value || undefined })}
          >
            <NativeSelectOption value="">{t("Tüm kurum")}</NativeSelectOption>
            <optgroup label={t("Yerleşik")}>
              {BUILTIN.map((b) => (
                <NativeSelectOption key={b.slug} value={b.slug}>
                  {t(b.key)}
                </NativeSelectOption>
              ))}
            </optgroup>
            {!!assistants.data?.length && (
              <optgroup label={t("Kurumun asistanları")}>
                {assistants.data.map((a) => (
                  <NativeSelectOption key={a.id} value={a.slug}>
                    {a.name}
                  </NativeSelectOption>
                ))}
              </optgroup>
            )}
          </NativeSelect>
        </div>
        {search.assistant && (
          <Button variant="ghost" onClick={() => go({ assistant: undefined })}>
            <ArrowLeftIcon aria-hidden /> {t("Tüm kurum")}
          </Button>
        )}
      </div>
      <VoiceCallsCard range={range} assistant={search.assistant} />
      {search.assistant ? (
        <AssistantView
          key={search.assistant}
          slug={search.assistant}
          range={range}
          assistantId={assistants.data?.find((a) => a.slug === search.assistant)?.id}
          avatar={assistants.data?.find((a) => a.slug === search.assistant)?.avatar ?? null}
          isOwner={me.role === "owner"}
        />
      ) : (
        <TenantView
          range={range}
          tab={search.tab ?? "assistants"}
          onTab={(tab) => go({ tab })}
          onAssistant={openAssistant}
        />
      )}
    </div>
  )
}
