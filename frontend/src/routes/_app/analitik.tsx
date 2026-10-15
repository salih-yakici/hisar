import { useId } from "react"
import { Link, createFileRoute, useNavigate } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"
import {
  ArrowLeftIcon,
  ClockIcon,
  CoinsIcon,
  DownloadIcon,
  MessageSquareIcon,
  MessagesSquareIcon,
  SearchXIcon,
  SmileIcon,
  SparklesIcon,
  TriangleAlertIcon,
} from "lucide-react"
import { z } from "zod"

import { AssistantAvatar } from "@/components/shared/assistant-avatar"
import { AssistantHealthPanel } from "@/components/shared/assistant-health"
import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { PageHeader } from "@/components/shared/page-header"
import { ProgressMeter } from "@/components/shared/progress-meter"
import { StatusBadge } from "@/components/shared/status-badge"
import { TrendPanel } from "@/components/shared/trend-panel"
import { Button } from "@/components/ui/button"
import { Label } from "@/components/ui/label"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { QualityRing } from "@/features/analytics/components/quality-ring"
import { QualityVsFeedbackChart } from "@/features/analytics/components/quality-vs-feedback-chart"
import { QuestionTopics } from "@/features/analytics/components/question-topics"
import { MissingKnowledge, Satisfaction } from "@/features/assistants/components/satisfaction"
import { useAssistantUsage, useAssistants } from "@/features/assistants/hooks/use-assistants"
import { useMe } from "@/features/auth/hooks/use-me"
import { QuestionInsightsToggle } from "@/features/tenant/components/question-insights-toggle"
import { useQuestionInsights } from "@/features/tenant/hooks/use-tenant"
import { ActivityHeatmap } from "@/features/analytics/components/activity-heatmap"
import { AttentionStrip, type Attention } from "@/features/analytics/components/attention-strip"
import { EntityExplorer, type ExplorerTab } from "@/features/analytics/components/entity-explorer"
import { HealthHeatmap } from "@/features/analytics/components/health-heatmap"
import { RangeTabs } from "@/features/analytics/components/range-tabs"
import { StatCard } from "@/features/analytics/components/stat-card"
import { usageCsv } from "@/features/analytics/csv"
import { flaggedAssistants, satisfactionRate } from "@/features/analytics/health"
import { useAssistantHealth } from "@/features/analytics/hooks/use-assistant-health"
import { useUsage } from "@/features/analytics/hooks/use-usage"
import { formatCompact, percentChange } from "@/features/analytics/metrics"
import { RANGES, rangeFor, type RangeKey } from "@/features/analytics/range"
import { useDocumentTitle } from "@/hooks/use-document-title"
import { useFormatSpend } from "@/lib/currency"
import { numberFormat } from "@/lib/format"

const searchSchema = z.object({
  aralik: z
    .enum(RANGES.map((r) => r.key) as [RangeKey, ...RangeKey[]])
    .optional()
    .catch(undefined),
  /** Asistan görünümü: slug (yerleşikler dahil); yoksa tüm kurum */
  asistan: z.string().max(80).optional().catch(undefined),
  sekme: z.enum(["asistanlar", "anahtarlar", "modeller"]).optional().catch(undefined),
})

export const Route = createFileRoute("/_app/analitik")({
  validateSearch: searchSchema,
  component: AnalyticsPage,
})

const BUILTIN = [
  { slug: "genel-asistan", key: "Genel asistan" },
  { slug: "dokuman-asistani", key: "Doküman asistanı" },
] as const
const pct = (part: number, whole: number) =>
  whole ? numberFormat({ style: "percent", maximumFractionDigits: 1 }).format(part / whole) : "—"
const seconds = (ms: number) => numberFormat({ maximumFractionDigits: 1 }).format(ms / 1000)

function download(name: string, content: string) {
  const url = URL.createObjectURL(new Blob([content], { type: "text/csv;charset=utf-8" }))
  const a = Object.assign(document.createElement("a"), { href: url, download: name })
  a.click()
  URL.revokeObjectURL(url)
}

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
  const range = search.aralik ?? "30g"
  const assistants = useAssistants()
  const pickerId = useId()
  // Sekme / görünüm değişince sayfa başa atlamaz (yalnızca adres güncellenir)
  const go = (next: Partial<z.infer<typeof searchSchema>>) =>
    void navigate({ search: (cur) => ({ ...cur, ...next }), replace: true, resetScroll: false })
  /** Kırılımdan / ısı haritasından asistan seçilince: görünüm başlığına yumuşakça gelinir (sayfa başına değil). */
  const openAssistant = (asistan: string) => {
    go({ asistan })
    requestAnimationFrame(() =>
      document.getElementById("analitik-gorunum")?.scrollIntoView({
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
              <Link to="/analitik/kosular" search={search.asistan ? { asistan: search.asistan } : {}}>
                {t("Koşular")}
              </Link>
            </Button>
            <RangeTabs value={range} onChange={(aralik) => go({ aralik })} />
          </div>
        }
      />
      <div id="analitik-gorunum" className="flex scroll-mt-20 flex-wrap items-end gap-3">
        <div className="flex min-w-0 flex-col gap-1.5 sm:w-80">
          <Label htmlFor={pickerId} className="text-[13px] text-muted-foreground">
            {t("Görünüm")}
          </Label>
          <NativeSelect
            id={pickerId}
            value={search.asistan ?? ""}
            onChange={(e) => go({ asistan: e.target.value || undefined })}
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
        {search.asistan && (
          <Button variant="ghost" onClick={() => go({ asistan: undefined })}>
            <ArrowLeftIcon aria-hidden /> {t("Tüm kurum")}
          </Button>
        )}
      </div>
      {search.asistan ? (
        <AssistantView
          key={search.asistan}
          slug={search.asistan}
          range={range}
          assistantId={assistants.data?.find((a) => a.slug === search.asistan)?.id}
          avatar={assistants.data?.find((a) => a.slug === search.asistan)?.avatar ?? null}
          isOwner={me.role === "owner"}
        />
      ) : (
        <TenantView
          range={range}
          tab={search.sekme ?? "asistanlar"}
          onTab={(sekme) => go({ sekme })}
          onAssistant={openAssistant}
        />
      )}
    </div>
  )
}

function TenantView({
  range,
  tab,
  onTab,
  onAssistant,
}: {
  range: RangeKey
  tab: ExplorerTab
  onTab: (tab: ExplorerTab) => void
  onAssistant: (slug: string) => void
}) {
  const { t } = useTranslation()
  const formatSpend = useFormatSpend()
  const usage = useUsage(range)
  const health = useAssistantHealth(range)
  if (usage.isPending) return <LoadingSkeleton rows={6} />
  if (usage.isError) return <ErrorState error={usage.error} onRetry={() => usage.refetch()} />
  const u = usage.data
  const h = health.data
  const rate = h ? satisfactionRate(h.assistants) : null
  const today = new Date()
  const daysInMonth = new Date(today.getFullYear(), today.getMonth() + 1, 0).getDate()
  const projection = (u.month_spend / today.getDate()) * daysInMonth
  const failedNow = u.totals.requests ? u.totals.failed / u.totals.requests : 0
  const failedBefore = u.previous.requests ? u.previous.failed / u.previous.requests : 0
  const spendChange = percentChange(u.totals.spend, u.previous.spend)
  const attention: Attention[] = [
    ...(spendChange != null && spendChange > 0.5 && u.totals.spend > 0
      ? [
          {
            tone: "warn" as const,
            text: t("Harcama önceki döneme göre %{{n}} arttı.", { n: Math.round(spendChange * 100) }),
          },
        ]
      : []),
    ...(failedNow > 0.05 && failedNow > failedBefore * 1.5
      ? [
          {
            tone: "bad" as const,
            text: t("Hatalı istek oranı {{rate}} — önceki dönemde {{before}}.", {
              rate: pct(u.totals.failed, u.totals.requests),
              before: pct(u.previous.failed, u.previous.requests),
            }),
          },
        ]
      : []),
    ...(u.monthly_budget && projection > u.monthly_budget
      ? [
          {
            tone: "warn" as const,
            text: t("Bu hızla ay sonu harcaması {{p}}; aylık bütçe {{b}}.", {
              p: formatSpend(projection),
              b: formatSpend(u.monthly_budget),
            }),
          },
        ]
      : []),
    ...(h ? flaggedAssistants(h.assistants) : []).map((a) => ({
      tone: "warn" as const,
      text: t("{{name}}: hata ya da bulamadım oranı yüksek.", { name: a.name }),
      action: () => onAssistant(a.slug),
    })),
  ]
  const rows = u.daily.map((d) => ({
    day: d.day,
    requests: d.metrics.requests,
    prompt: d.metrics.prompt_tokens,
    completion: d.metrics.completion_tokens,
    spend: d.metrics.spend,
    failed: d.metrics.failed,
    ok: d.metrics.requests - d.metrics.failed,
  }))
  const { start, end } = rangeFor(range)
  return (
    <>
      <AttentionStrip items={attention} />
      <div className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-5">
        <StatCard
          label={t("İstek")}
          icon={MessagesSquareIcon}
          value={formatCompact(u.totals.requests)}
          change={percentChange(u.totals.requests, u.previous.requests)}
        />
        <StatCard
          label={t("Token")}
          icon={SparklesIcon}
          value={formatCompact(u.totals.tokens)}
          change={percentChange(u.totals.tokens, u.previous.tokens)}
          hint={t("{{input}} girdi · {{output}} çıktı", {
            input: formatCompact(u.totals.prompt_tokens),
            output: formatCompact(u.totals.completion_tokens),
          })}
        />
        <StatCard
          label={t("Harcama")}
          icon={CoinsIcon}
          value={formatSpend(u.totals.spend)}
          change={spendChange}
          hint={t("Ay sonu tahmini {{p}}", { p: formatSpend(projection) })}
        />
        <StatCard
          label={t("Hatalı istek")}
          icon={TriangleAlertIcon}
          value={pct(u.totals.failed, u.totals.requests)}
          hint={t("{{n}} istek", { n: formatCompact(u.totals.failed) })}
        />
        <StatCard
          label={t("Memnuniyet")}
          icon={SmileIcon}
          value={rate == null ? "—" : numberFormat({ style: "percent", maximumFractionDigits: 0 }).format(rate)}
          hint={
            h
              ? t("{{up}} beğeni · {{down}} beğenmeme", {
                  up: h.assistants.reduce((n, a) => n + a.liked, 0),
                  down: h.assistants.reduce((n, a) => n + a.disliked, 0),
                })
              : undefined
          }
        />
      </div>
      {u.monthly_budget != null && u.monthly_budget > 0 && (
        <div className="rounded-xl border bg-card p-4 shadow-xs sm:p-5">
          <ProgressMeter
            label={t("Aylık bütçe")}
            value={u.month_spend}
            max={u.monthly_budget}
            tone={
              u.month_spend >= u.monthly_budget * 0.9
                ? "danger"
                : u.month_spend >= u.monthly_budget * 0.7
                  ? "warning"
                  : "primary"
            }
            detail={t("{{spent}} / {{budget}} · ayın 1'inde yenilenir", {
              spent: formatSpend(u.month_spend),
              budget: formatSpend(u.monthly_budget),
            })}
          />
        </div>
      )}
      <TrendPanel
        title={t("Trend")}
        description={t(
          "Kurumun bütün model çağrıları: API anahtarları, asistanlar, gömme. Asistan sağlığı yalnızca asistan çağrılarını sayar; doğrudan API'den gelen hatalar orada görünmez."
        )}
        rows={rows}
        actions={
          <Button
            variant="outline"
            size="icon"
            aria-label={t("CSV olarak indir")}
            onClick={() => download(`hisar-kullanim-${u.start}-${u.end}.csv`, usageCsv(u))}
          >
            <DownloadIcon aria-hidden />
          </Button>
        }
        metrics={[
          {
            value: "requests",
            label: t("İstek"),
            series: [
              { key: "ok", label: t("Başarılı"), color: "var(--chart-1)", stack: "r" },
              { key: "failed", label: t("Hatalı"), color: "var(--destructive)", stack: "r" },
            ],
          },
          {
            value: "tokens",
            label: t("Token"),
            series: [
              { key: "prompt", label: t("Girdi"), color: "var(--chart-1)", stack: "t" },
              { key: "completion", label: t("Çıktı"), color: "var(--chart-2)", stack: "t" },
            ],
          },
          {
            value: "spend",
            label: t("Harcama"),
            series: [{ key: "spend", label: t("Harcama"), color: "var(--chart-4)" }],
            format: (v) => formatSpend(v),
          },
        ]}
      />
      <ActivityHeatmap daily={u.daily} />
      <EntityExplorer
        assistants={u.by_assistant}
        keys={u.by_key}
        models={u.by_model}
        daily={u.daily}
        tab={tab}
        onTab={onTab}
        onAssistant={onAssistant}
      />
      {health.isPending ? (
        <LoadingSkeleton rows={4} />
      ) : health.isError ? (
        <ErrorState error={health.error} onRetry={() => health.refetch()} />
      ) : (
        <AssistantHealthPanel
          report={health.data}
          overview={
            <section className="rounded-xl border bg-card p-5 shadow-xs">
              <HealthHeatmap
                start={start}
                end={end}
                rows={health.data.assistants.map((a) => ({ slug: a.slug, name: a.name }))}
                daily={health.data.daily}
                onSelect={onAssistant}
              />
            </section>
          }
        />
      )}
    </>
  )
}

function AssistantView({
  slug,
  range,
  assistantId,
  avatar,
  isOwner,
}: {
  slug: string
  range: RangeKey
  assistantId?: string
  avatar: string | null
  isOwner: boolean
}) {
  const { t } = useTranslation()
  const formatSpend = useFormatSpend()
  const { start, end } = rangeFor(range)
  const insights = useAssistantUsage(slug, start, end)
  const questionSetting = useQuestionInsights()
  if (insights.isPending) return <LoadingSkeleton rows={6} />
  if (insights.isError) return <ErrorState error={insights.error} onRetry={() => insights.refetch()} />
  const d = insights.data
  const h = d.health
  const { up, down } = d.satisfaction
  const healthByDay = new Map(d.health_daily.map((x) => [x.day, x]))
  const rows = d.daily.map((day) => {
    const hd = healthByDay.get(day.day)
    const errors = hd?.errors ?? 0
    const notFound = hd?.not_found ?? 0
    return {
      day: day.day,
      requests: day.metrics.requests,
      spend: day.metrics.spend,
      answered: Math.max(0, (hd?.runs ?? 0) - errors - notFound),
      not_found: notFound,
      errors,
    }
  })
  const chatTarget = d.builtin ? (slug === "genel-asistan" ? "genel" : undefined) : (assistantId ?? undefined)
  return (
    <>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex min-w-0 items-center gap-3">
          <AssistantAvatar avatar={avatar} seed={slug} name={d.name} assistantId={assistantId} size="lg" />
          <h2 className="truncate text-xl font-semibold">{d.name}</h2>
          <StatusBadge tone="neutral">{d.builtin ? t("Yerleşik") : t("Kurum asistanı")}</StatusBadge>
        </div>
        <div className="flex gap-2">
          {chatTarget && (
            <Button asChild variant="outline" size="sm">
              <Link to="/sohbet" search={{ ile: chatTarget }}>
                <MessageSquareIcon aria-hidden /> {t("Sohbette dene")}
              </Link>
            </Button>
          )}
          {assistantId && (
            <Button asChild variant="outline" size="sm">
              <Link to="/asistanlar/$assistantId" params={{ assistantId }}>
                {t("Asistanı düzenle")}
              </Link>
            </Button>
          )}
        </div>
      </div>
      <div className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-5">
        <StatCard label={t("İstek")} icon={MessagesSquareIcon} value={formatCompact(d.totals.requests)} />
        <StatCard label={t("Harcama")} icon={CoinsIcon} value={formatSpend(d.totals.spend)} />
        <StatCard
          label={t("Ortalama süre")}
          icon={ClockIcon}
          value={h ? t("{{n}} sn", { n: seconds(h.avg_ms) }) : "—"}
          hint={h ? t("En yavaş %5: {{n}} sn", { n: seconds(h.p95_ms) }) : undefined}
        />
        <StatCard
          label={t("Bulamadım")}
          icon={SearchXIcon}
          value={h ? pct(h.not_found, h.runs) : "—"}
          hint={h ? t("Hata {{rate}}", { rate: pct(h.errors, h.runs) }) : undefined}
        />
        <StatCard
          label={t("Memnuniyet")}
          icon={SmileIcon}
          value={up + down ? pct(up, up + down) : "—"}
          hint={t("{{up}} beğeni · {{down}} beğenmeme", { up, down })}
        />
      </div>
      <div className="grid gap-4 xl:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
        <QualityRing
          evals={d.evals}
          empty={
            d.builtin ? (
              t("Yerleşik asistanın değerlendirme seti yok; kaliteyi kullanıcı geri bildirimiyle izle.")
            ) : (
              <span className="flex flex-col items-start gap-2">
                {t("Henüz ölçülmedi. Bir soru seti oluşturup değerlendirmeyi çalıştır.")}
                {assistantId && (
                  <Button asChild size="sm" variant="outline">
                    <Link to="/asistanlar/$assistantId" params={{ assistantId }} search={{ adim: "dene" }}>
                      {t("Değerlendirmeyi çalıştır")}
                    </Link>
                  </Button>
                )}
              </span>
            )
          }
        />
        <QualityVsFeedbackChart insights={d} />
      </div>
      <TrendPanel
        title={t("Trend")}
        rows={rows}
        metrics={[
          {
            value: "requests",
            label: t("İstek"),
            series: [{ key: "requests", label: t("İstek"), color: "var(--chart-1)" }],
          },
          {
            value: "health",
            label: t("Sonuç"),
            series: [
              { key: "answered", label: t("Cevaplandı"), color: "var(--success)", stack: "h" },
              { key: "not_found", label: t("Bulamadım"), color: "var(--warning)", stack: "h" },
              { key: "errors", label: t("Hata"), color: "var(--destructive)", stack: "h" },
            ],
          },
          {
            value: "spend",
            label: t("Harcama"),
            series: [{ key: "spend", label: t("Harcama"), color: "var(--chart-4)" }],
            format: (v) => formatSpend(v),
          },
        ]}
      />
      <section className="flex flex-col gap-3 rounded-xl border bg-card p-5 shadow-xs">
        <h2 className="text-base font-semibold">{t("Günlük sağlık")}</h2>
        <HealthHeatmap start={start} end={end} rows={[{ slug: d.slug, name: d.name }]} daily={d.health_daily} />
      </section>
      <div className="grid gap-4 xl:grid-cols-2">
        <Satisfaction
          insights={d}
          candidates={
            assistantId ? (
              <Button asChild variant="outline" size="sm">
                <Link
                  to="/asistanlar/$assistantId"
                  params={{ assistantId }}
                  search={{ adim: "dene", sekme: "adaylar" }}
                >
                  {t("Adaylara bak")}
                </Link>
              </Button>
            ) : undefined
          }
        />
        <MissingKnowledge
          insights={d}
          upload={
            <Button asChild variant="outline" size="sm">
              <Link to="/koleksiyonlar">{t("Doküman yükle")}</Link>
            </Button>
          }
        />
      </div>
      {!d.builtin && (
        <QuestionTopics
          insights={d}
          minPeople={questionSetting.data?.min_people ?? 5}
          enable={<QuestionInsightsToggle isOwner={isOwner} />}
        />
      )}
      <AssistantHealthPanel
        report={{
          start: d.start,
          end: d.end,
          retention_days: d.retention_days,
          assistants: h ? [h] : [],
          guard_blocks: d.guard_blocks,
          connections: d.connections,
          recent_errors: d.recent_errors,
          daily: d.health_daily,
          pending_candidates: d.satisfaction.pending_candidates,
        }}
      />
    </>
  )
}
