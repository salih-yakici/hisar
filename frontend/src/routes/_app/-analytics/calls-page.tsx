import { Link } from "@tanstack/react-router"
import { useId } from "react"
import { useTranslation } from "react-i18next"
import { z } from "zod"
import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { PageHeader } from "@/components/shared/page-header"
import { Button } from "@/components/ui/button"
import { Label } from "@/components/ui/label"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { useAssistants } from "@/features/assistants/hooks/use-assistants"
import { useMe } from "@/features/auth/hooks/use-me"
import { STAGES, formatSeconds, percent, voiceInsights } from "@/features/analytics/calls"
import { AnalyticsNav } from "@/features/analytics/components/analytics-nav"
import { ChartCard } from "@/features/analytics/components/kit/chart-card"
import { InsightCards, type Insight } from "@/features/analytics/components/kit/insight-cards"
import { KpiTile } from "@/features/analytics/components/kit/kpi-tile"
import { RankBars } from "@/features/analytics/components/kit/rank-bars"
import { TopicBlocks } from "@/features/analytics/components/kit/topic-blocks"
import { RangeTabs } from "@/features/analytics/components/range-tabs"
import { StageTable } from "@/features/analytics/components/call-metrics"
import { DailyOutcome, FunnelBars, LatencyBudget, WeeklyMood } from "@/features/analytics/components/voice-chart-parts"
import { useCallStats } from "@/features/analytics/hooks/use-calls"
import { GENERAL_ASSISTANT } from "@/lib/builtin-assistants"
import { useGeneralIdentity } from "@/lib/tenant-limits/hooks"
import type { components } from "@/lib/api-types.gen"
import { rangeFor, DEFAULT_RANGE, rangeSearch } from "@/features/analytics/range"
import { useDocumentTitle } from "@/hooks/use-document-title"
import { formatNumber, numberFormat, formatPercent } from "@/lib/format"
import { can } from "@/lib/permissions"
import { CHECK_TARGET, ERROR_RATE, LATENCY_P50_MS } from "@/lib/health-thresholds"
import { getRouteApi } from "@tanstack/react-router"

const route = getRouteApi("/_app/analytics_/calls/")

export const searchSchema = z.object({
  range: rangeSearch,
  assistant: z.string().max(80).optional().catch(undefined),
})

/** Analitik › Sesli görüşmeler (yeniden tasarım, seviye 1; SES S6b): kurala dayalı bulgular, dört gösterge, görüşme
 * hunisi, gecikme bütçesi, günlük sonuç, haftalık ton, kalite kontrol listesi, arama nedenleri. Görüşme listesi ve
 * transkript bir grafikten ya da "Tüm görüşmeler"den (seviye 2–3). Kurum yöneticisine. */
export function CallsPage() {
  const { t } = useTranslation()
  useDocumentTitle(t("Sesli görüşmeler"))
  const me = useMe()
  const canManage = can(me, "voice.calls.view")
  const search = route.useSearch()
  const navigate = route.useNavigate()
  const assistants = useAssistants()
  const pickerId = useId()
  const range = search.range ?? DEFAULT_RANGE
  const { start, end } = rangeFor(range)
  const generalName = useGeneralIdentity().name
  const stats = useCallStats(start, end, search.assistant, canManage)
  const go = (next: Partial<z.infer<typeof searchSchema>>) =>
    void navigate({ search: (cur) => ({ ...cur, ...next }), replace: true, resetScroll: false })
  const list = (
    extra: {
      check?: string
      check_result?: NonNullable<components["schemas"]["CheckOut"]["result"]>
      errors?: boolean
      sentiment?: components["schemas"]["Sentiment"]
    } = {}
  ) => void navigate({ to: "/analytics/calls/list", search: { range, assistant: search.assistant, ...extra } })
  // Genel sohbette de sesli görüşme var (GSA): genel asistan süzgeçte önde
  const voiceAssistants = [
    { slug: GENERAL_ASSISTANT, name: generalName },
    ...(assistants.data ?? []).filter((a) => a.voice || a.slug === search.assistant),
  ]
  const header = (
    <PageHeader
      title={t("Sesli görüşmeler")}
      description={t(
        "Sanal temsilcinin sesli görüşmeleri: çağrı, süre, hata, kalite; her görüşmenin yazısı ve analizi."
      )}
      actions={
        canManage ? (
          <div className="flex flex-wrap items-center gap-2">
            <AnalyticsNav current="calls" range={range} assistant={search.assistant} />
            <RangeTabs value={range} onChange={(range) => go({ range })} />
          </div>
        ) : undefined
      }
    />
  )
  if (!canManage) {
    return (
      <>
        {header}
        <EmptyState description={t("Sesli görüşmeleri kurum yöneticileri görür.")} />
      </>
    )
  }
  const s = stats.data
  const insights: Insight[] = s
    ? voiceInsights(s, t).map((i) => ({
        ...i,
        action:
          i.id === "check" && i.check
            ? { label: t("Bu görüşmeleri aç"), onSelect: () => list({ check: i.check, check_result: "not_met" }) }
            : i.id === "errors"
              ? { label: t("Hatalı görüşmeler"), onSelect: () => list({ errors: true }) }
              : undefined,
      }))
    : []
  const stageHint = s
    ? Object.entries(s.errors_by_stage)
        .map(([k, n]) => `${t(STAGES[k] ?? k)} ${n}`)
        .join(" · ")
    : ""
  const checks = (s?.checks ?? [])
    .flatMap((c) => (c.met + c.failed ? [{ c, rate: c.met / (c.met + c.failed) }] : []))
    .sort((a, b) => a.rate - b.rate)
  const under = checks.filter((x) => x.rate < CHECK_TARGET).length
  const moods = s ? Object.values(s.sentiments).reduce((a, b) => a + b, 0) : 0

  return (
    <div className="flex flex-col gap-6">
      {header}
      <div className="flex flex-wrap items-end gap-3">
        <div className="flex min-w-0 flex-col gap-1.5 sm:w-80">
          <Label htmlFor={pickerId} className="text-label text-muted-foreground">
            {t("Asistan")}
          </Label>
          <NativeSelect
            id={pickerId}
            value={search.assistant ?? ""}
            onChange={(e) => go({ assistant: e.target.value || undefined })}
          >
            <NativeSelectOption value="">{t("Bütün sesli asistanlar")}</NativeSelectOption>
            {voiceAssistants.map((a) => (
              <NativeSelectOption key={a.slug} value={a.slug}>
                {a.name}
              </NativeSelectOption>
            ))}
          </NativeSelect>
        </div>
      </div>

      {stats.isPending ? (
        <LoadingSkeleton rows={6} />
      ) : stats.isError ? (
        <ErrorState error={stats.error} onRetry={() => stats.refetch()} />
      ) : !s || s.calls === 0 ? (
        <EmptyState
          description={t(
            "Bu dönemde sesli görüşme yok. Ses kanalı açık bir asistanla Playground ya da Sohbet'ten görüşme başlatınca burada görünür."
          )}
          action={
            <Button asChild variant="outline">
              <Link to="/playground">{t("Playground'a git")}</Link>
            </Button>
          }
        />
      ) : (
        <>
          <InsightCards items={insights} />
          <section aria-label={t("Özet göstergeler")} className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <KpiTile
              label={t("Çağrı")}
              value={formatNumber(s.calls)}
              spark={s.daily.map((d) => d.calls)}
              sparkColor="var(--voice)"
              hint={t("Günde ortalama {{n}}", {
                n: numberFormat({ maximumFractionDigits: 1 }).format(s.calls / Math.max(1, s.daily.length)),
              })}
              onSelect={() => list()}
            />
            <KpiTile
              label={t("Ortalama süre")}
              value={formatSeconds(s.avg_duration_s, t)}
              hint={t("Görüşme başına {{n}} soru-cevap", {
                n: s.avg_turns == null ? "—" : numberFormat({ maximumFractionDigits: 1 }).format(s.avg_turns),
              })}
            />
            <KpiTile
              label={t("Hata oranı")}
              value={percent(s.error_rate)}
              delta={
                (s.error_rate ?? 0) >= ERROR_RATE.warn
                  ? { text: t("yüksek"), tone: "bad" }
                  : { text: t("normal"), tone: "neutral" }
              }
              hint={stageHint || t("En az bir hatası olan görüşme")}
              spark={s.daily.map((d) => (d.calls ? d.errored / d.calls : 0))}
              sparkColor="var(--destructive)"
              onSelect={() => list({ errors: true })}
            />
            <KpiTile
              label={t("Kalite puanı")}
              value={percent(s.avg_quality)}
              hint={t("{{count}} görüşme analiz edildi", { count: s.analyzed })}
            />
          </section>

          <div className="grid gap-5 xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
            <ChartCard
              id="vc-funnel"
              accent="voice"
              title={t("Görüşmeler nasıl ilerliyor?")}
              takeaway={
                s.funnel.started
                  ? t("Başlayan her 100 görüşmeden {{n}} tanesi hatasız ve olumlu tonla bitti.", {
                      n: Math.round((s.funnel.positive / s.funnel.started) * 100),
                    })
                  : undefined
              }
              footnote={t("Hatasız bitti basamağı hatalı görüşmeleri, son basamak olumlu görüşmeleri açar.")}
            >
              <FunnelBars
                funnel={s.funnel}
                onStep={(step) =>
                  list(step === "clean" ? { errors: true } : step === "positive" ? { sentiment: "positive" } : {})
                }
              />
            </ChartCard>
            <ChartCard
              id="vc-latency"
              title={t("Gecikme bütçesi")}
              takeaway={
                s.latency_pct.total?.p50_ms != null
                  ? (s.latency_pct.total.p50_ms ?? 0) <= LATENCY_P50_MS
                    ? t("Tipik turda hedefin altındayız.")
                    : t("Tipik tur hedefin üstünde.")
                  : undefined
              }
              note={t("En büyük pay genellikle yanıt üretiminde.")}
              legend={[
                { label: t("Yazıya dökme"), color: "var(--chart-2)" },
                { label: t("Yanıt üretimi"), color: "var(--chart-1)" },
                { label: t("Seslendirme"), color: "var(--voice)" },
              ]}
            >
              <LatencyBudget pct={s.latency_pct} />
              <StageTable stats={s} />
            </ChartCard>
          </div>

          <div className="grid gap-5 xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
            <ChartCard
              id="vc-daily"
              title={t("Günlük çağrı ve sonuç")}
              legend={[
                { label: t("Tamamlandı"), color: "var(--chart-1)" },
                { label: t("Kullanıcı kapattı"), color: "var(--muted-foreground)" },
                { label: t("Hata"), color: "var(--destructive)" },
              ]}
            >
              <DailyOutcome daily={s.daily} />
            </ChartCard>
            <ChartCard
              id="vc-mood"
              title={t("Kullanıcının tonu, haftalık")}
              takeaway={
                moods
                  ? t("Olumsuz ton genel olarak {{p}}.", { p: percent((s.sentiments.negative ?? 0) / moods) })
                  : undefined
              }
              legend={[
                { label: t("Olumlu"), color: "var(--success)" },
                { label: t("Nötr"), color: "var(--muted-foreground)" },
                { label: t("Olumsuz"), color: "var(--destructive)" },
              ]}
            >
              {s.weekly.length ? (
                <WeeklyMood weekly={s.weekly} />
              ) : (
                <EmptyState description={t("Analiz edilen görüşme yok.")} />
              )}
            </ChartCard>
          </div>

          <div className="grid gap-5 xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
            <ChartCard
              id="vc-checks"
              title={t("Kalite kontrol listesi")}
              takeaway={
                checks.length
                  ? under
                    ? t("{{n}} madde hedefin ({{target}}) altında.", { n: under, target: formatPercent(CHECK_TARGET) })
                    : t("Bütün maddeler hedefte ({{target}}).", { target: formatPercent(CHECK_TARGET) })
                  : undefined
              }
              footnote={t("Siyah çizgi: hedef {{target}}. Maddeye tıkla, uymayan görüşmeler açılır.", {
                target: formatPercent(CHECK_TARGET),
              })}
            >
              {checks.length ? (
                <RankBars
                  label={t("Kontrol maddeleri")}
                  max={1}
                  target={CHECK_TARGET}
                  lowLabel={t("hedefin altında")}
                  color="var(--success)"
                  rows={checks.map(({ c, rate }) => ({
                    key: c.item,
                    label: c.item,
                    value: rate,
                    display: percent(rate),
                    low: rate < CHECK_TARGET,
                    onSelect: () => list({ check: c.item, check_result: "not_met" }),
                  }))}
                />
              ) : (
                <EmptyState
                  description={t(
                    "Asistanın ses kanalı ayarlarına kalite kontrol listesi eklenince madde madde uyum burada görünür."
                  )}
                />
              )}
            </ChartCard>
            <ChartCard
              id="vc-topics"
              title={t("Neden arıyorlar?")}
              takeaway={s.topics[0] ? t("En sık konu: {{label}}.", { label: s.topics[0][0] }) : undefined}
            >
              {s.topics.length ? (
                <TopicBlocks
                  label={t("Konular")}
                  blocks={s.topics.map(([label, n]) => ({
                    key: label,
                    label,
                    count: n,
                    meta: t("{{n}} görüşme", { n }),
                  }))}
                />
              ) : (
                <EmptyState description={t("Analiz edilen görüşme yok.")} />
              )}
            </ChartCard>
          </div>

          <section className="flex flex-wrap items-center gap-x-5 gap-y-2 rounded-xl border border-dashed bg-card px-5 py-4">
            <h2 className="text-sm font-semibold">{t("Görüşme kayıtları")}</h2>
            <span className="text-label text-muted-foreground">
              {t("Liste ve transkriptler; açmak denetim kaydına yazılır. Yazı {{days}} gün saklanır.", {
                days: s.retention_days,
              })}
            </span>
            <button
              type="button"
              onClick={() => list()}
              className="rounded-sm text-sm font-semibold text-primary outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
            >
              {t("Tüm görüşmeler ({{n}})", { n: formatNumber(s.calls) })} →
            </button>
          </section>
        </>
      )}
    </div>
  )
}
