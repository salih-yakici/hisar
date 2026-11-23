import { useId } from "react"
import { createFileRoute, useNavigate } from "@tanstack/react-router"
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
import { AnalyticsNav } from "@/features/analytics/components/analytics-nav"
import { RANGES, DEFAULT_RANGE } from "@/features/analytics/range"
import type { RangeKey } from "@/features/analytics/range"
import { useDocumentTitle } from "@/hooks/use-document-title"
import { AssistantView } from "./-analytics/assistant-view"
import { BUILTIN_ASSISTANTS } from "@/lib/builtin-assistants"
import { TenantView } from "@/features/analytics/components/tenant-view"
import { can } from "@/lib/permissions"

const searchSchema = z.object({
  range: z
    .enum(RANGES.map((r) => r.key) as [RangeKey, ...RangeKey[]])
    .optional()
    .catch(undefined),
  /** Asistan görünümü: slug (yerleşikler dahil); yoksa tüm kurum */
  assistant: z.string().max(80).optional().catch(undefined),
})
export const Route = createFileRoute("/_app/analytics")({
  validateSearch: searchSchema,
  component: AnalyticsPage,
})
/**
 * Analitik: tüm kurum (kümülatif) ya da üstteki seçiciyle tek asistan. Durum URL'de (dönem, görünüm):
 * bağlantı paylaşılabilir. Kurum yöneticisine; soru / cevap içeriği yok, yalnızca sayılar.
 */
function AnalyticsPage() {
  const { t } = useTranslation()
  useDocumentTitle(t("Analitik"))
  const me = useMe()
  const canManage = can(me, "analytics.view")
  const search = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  const range = search.range ?? DEFAULT_RANGE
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
            <AnalyticsNav current="overview" range={range} assistant={search.assistant} />
            <RangeTabs value={range} onChange={(range) => go({ range })} />
          </div>
        }
      />
      <div id="analytics-view" className="flex scroll-mt-20 flex-wrap items-end gap-3">
        <div className="flex min-w-0 flex-col gap-1.5 sm:w-80">
          <Label htmlFor={pickerId} className="text-label text-muted-foreground">
            {t("Görünüm")}
          </Label>
          <NativeSelect
            id={pickerId}
            value={search.assistant ?? ""}
            onChange={(e) => go({ assistant: e.target.value || undefined })}
          >
            <NativeSelectOption value="">{t("Tüm kurum")}</NativeSelectOption>
            <optgroup label={t("Yerleşik")}>
              {BUILTIN_ASSISTANTS.map((b) => (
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
      {search.assistant ? (
        <AssistantView
          key={search.assistant}
          slug={search.assistant}
          range={range}
          assistantId={assistants.data?.find((a) => a.slug === search.assistant)?.id}
          avatar={assistants.data?.find((a) => a.slug === search.assistant)?.avatar ?? null}
          isOwner={can(me, "conversations.insights.manage")}
          onOutcome={(kind) =>
            void navigate({
              to: "/analytics/outcome/$kind",
              params: { kind },
              search: { range, assistant: search.assistant },
            })
          }
        />
      ) : (
        <TenantView
          range={range}
          onAssistant={openAssistant}
          onOutcome={(kind) => void navigate({ to: "/analytics/outcome/$kind", params: { kind }, search: { range } })}
          onRecords={() => void navigate({ to: "/analytics/records", search: { range } })}
        />
      )}
    </div>
  )
}
