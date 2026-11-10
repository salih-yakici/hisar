/** Analitik › asistan görünümü (yeniden tasarım 2026-11-10): genel bakışla aynı iskelet — kurala dayalı bulgular, dört
 * gösterge, kanal kullanımı ve soru sonuçları, kalite (değerlendirme ve geri bildirim), konular ve yoğunluk. Metin
 * ağırlıklı paneller (memnuniyet nedenleri, eksik bilgi, soru konuları, sağlık ayrıntısı) kapalı "Satır satır
 * ayrıntılar" bölümünde. */
import { Link } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"
import { MessageSquareIcon } from "lucide-react"
import { AssistantAvatar } from "@/components/shared/assistant-avatar"
import { AssistantHealthPanel } from "@/components/shared/assistant-health"
import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { ChartCard } from "@/features/analytics/components/kit/chart-card"
import { Donut } from "@/features/analytics/components/kit/donut"
import { InsightCards, type Insight } from "@/features/analytics/components/kit/insight-cards"
import { KpiTile } from "@/features/analytics/components/kit/kpi-tile"
import { TopicBlocks } from "@/features/analytics/components/kit/topic-blocks"
import { ActivityGrid, ChannelChart, peakOf } from "@/features/analytics/components/overview/charts"
import { QualityRing } from "@/features/analytics/components/quality-ring"
import { QualityVsFeedbackChart } from "@/features/analytics/components/quality-vs-feedback-chart"
import { QuestionTopics } from "@/features/analytics/components/question-topics"
import { HealthHeatmap } from "@/features/analytics/components/health-heatmap"
import type { OutcomeKind } from "@/features/analytics/components/tenant-view"
import { usePatterns } from "@/features/analytics/hooks/use-patterns"
import { CHANNEL_COLORS, assistantInsights, channelRows, channelTakeaway } from "@/features/analytics/overview"
import { rangeFor } from "@/features/analytics/range"
import type { RangeKey } from "@/features/analytics/range"
import { CHANNELS } from "@/features/analytics/runs"
import { MissingKnowledge, Satisfaction } from "@/features/assistants/components/satisfaction"
import { useAssistantUsage } from "@/features/assistants/hooks/use-assistants"
import { QuestionInsightsToggle } from "@/features/tenant/components/question-insights-toggle"
import { useQuestionInsights } from "@/features/tenant/hooks/use-tenant"
import { formatNumber, numberFormat } from "@/lib/format"
import { seconds } from "@/features/analytics/components/format"

const percent = (v: number | null) =>
  v == null ? "—" : numberFormat({ style: "percent", maximumFractionDigits: 0 }).format(v)

function days(start: string, end: string): string[] {
  const out: string[] = []
  for (let d = new Date(`${start}T00:00:00`); d <= new Date(`${end}T00:00:00`); d.setDate(d.getDate() + 1)) {
    out.push(`${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`)
  }
  return out
}

export function AssistantView({
  slug,
  range,
  assistantId,
  avatar,
  isOwner,
  onOutcome,
}: {
  slug: string
  range: RangeKey
  assistantId?: string
  avatar: string | null
  isOwner: boolean
  onOutcome: (kind: OutcomeKind) => void
}) {
  const { t } = useTranslation()
  const { start, end } = rangeFor(range)
  const insights = useAssistantUsage(slug, start, end)
  const patterns = usePatterns(range, slug)
  const questionSetting = useQuestionInsights()
  if (insights.isPending) return <LoadingSkeleton rows={6} />
  if (insights.isError) return <ErrorState error={insights.error} onRetry={() => insights.refetch()} />
  const d = insights.data
  const h = d.health
  const p = patterns.data
  const { up, down } = d.satisfaction
  const runs = h?.runs ?? 0
  const chatTarget = d.builtin ? (slug === "general-assistant" ? "general" : undefined) : (assistantId ?? undefined)
  const channelLabel = (k: string) => t(CHANNELS[k] ?? k)
  const channel = p ? channelRows(p, days(start, end)) : null
  const channelTake = channel ? channelTakeaway(channel.keys, channel.rows, channelLabel, t) : null
  const items: Insight[] = assistantInsights(
    {
      runs,
      notFound: h?.not_found ?? 0,
      errors: h?.errors ?? 0,
      p95ms: h?.p95_ms ?? 0,
      up,
      down,
      reasons: d.satisfaction.reasons,
      errorsByCategory: h?.errors_by_category ?? {},
      topics: d.topics,
    },
    t
  ).map((i) => ({
    ...i,
    action:
      i.id === "not_found"
        ? { label: t("Cevapsız sorular"), onSelect: () => onOutcome("not_found") }
        : i.id === "errors"
          ? { label: t("Hatalı çağrılar"), onSelect: () => onOutcome("error") }
          : undefined,
  }))
  const okSpark = d.health_daily.map((x) => (x.runs ? (x.runs - x.errors - x.not_found) / x.runs : 0))
  const satSpark = d.satisfaction_daily.map((x) => (x.up + x.down ? x.up / (x.up + x.down) : 0))
  const peak = p ? peakOf(p.activity) : null
  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex min-w-0 items-center gap-3">
          <AssistantAvatar avatar={avatar} seed={slug} name={d.name} assistantId={assistantId} size="lg" />
          <h2 className="truncate text-xl font-semibold">{d.name}</h2>
          <StatusBadge tone="neutral">{d.builtin ? t("Yerleşik") : t("Kurum asistanı")}</StatusBadge>
        </div>
        <div className="flex gap-2">
          {chatTarget && (
            <Button asChild variant="outline" size="sm">
              <Link to="/chat" search={{ assistant: chatTarget }}>
                <MessageSquareIcon aria-hidden /> {t("Sohbette dene")}
              </Link>
            </Button>
          )}
          {assistantId && (
            <Button asChild variant="outline" size="sm">
              <Link to="/assistants/$assistantId" params={{ assistantId }}>
                {t("Asistanı düzenle")}
              </Link>
            </Button>
          )}
        </div>
      </div>
      <InsightCards items={items} />

      <section aria-label={t("Özet göstergeler")} className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KpiTile
          label={t("Asistan çağrısı")}
          value={formatNumber(runs)}
          hint={t("{{n}} model isteği", { n: formatNumber(d.totals.requests) })}
          spark={d.daily.map((x) => x.metrics.requests)}
        />
        <KpiTile
          label={t("Kaynaklı cevap oranı")}
          value={percent(runs ? (h?.answered ?? 0) / runs : null)}
          hint={t("Kaynak bulunamadı {{nf}} · hata {{err}}", {
            nf: percent(runs ? (h?.not_found ?? 0) / runs : null),
            err: percent(runs ? (h?.errors ?? 0) / runs : null),
          })}
          spark={okSpark}
          onSelect={() => onOutcome("answered")}
        />
        <KpiTile
          label={t("Olumlu geri bildirim")}
          value={percent(up + down ? up / (up + down) : null)}
          hint={t("{{up}} beğeni · {{down}} beğenmeme", { up, down })}
          spark={satSpark}
        />
        <KpiTile
          label={t("Yanıt süresi")}
          value={h ? t("{{n}} sn", { n: seconds(h.avg_ms) }) : "—"}
          hint={h ? t("En yavaş %5: {{n}} sn", { n: seconds(h.p95_ms) }) : undefined}
        />
      </section>

      <div className="grid gap-5 xl:grid-cols-[minmax(0,5fr)_minmax(0,3fr)]">
        <ChartCard
          id="as-channels"
          title={t("Kullanım nereden geliyor?")}
          takeaway={channelTake}
          legend={channel?.keys.map((k) => ({
            label: channelLabel(k),
            color: CHANNEL_COLORS[k] ?? "var(--muted-foreground)",
          }))}
          footnote={t("Asistan çağrıları; kesik çizgi asistan yayını.")}
        >
          {channel && channel.keys.length > 0 ? (
            <ChannelChart rows={channel.rows} keys={channel.keys} label={channelLabel} events={p?.events ?? []} />
          ) : (
            <EmptyState description={t("Bu dönemde asistan çağrısı yok.")} />
          )}
        </ChartCard>
        <ChartCard
          id="as-outcome"
          title={t("Sorular nasıl sonuçlandı?")}
          takeaway={
            runs
              ? t("Her 100 sorudan {{n}} tanesi kaynaklı cevap aldı.", {
                  n: Math.round(((h?.answered ?? 0) / runs) * 100),
                })
              : undefined
          }
          footnote={t("Bir satıra tıkla: o sonuçtaki çağrılar açılır.")}
        >
          {h && runs ? (
            <Donut
              label={t("Soru sonuçları")}
              center={percent(h.answered / runs)}
              centerLabel={t("cevaplandı")}
              highlight={h.not_found / runs >= 0.1 ? "not_found" : undefined}
              slices={[
                {
                  key: "answered",
                  label: t("Cevaplandı"),
                  value: h.answered,
                  color: "var(--success)",
                  onSelect: () => onOutcome("answered"),
                },
                {
                  key: "not_found",
                  label: t("Kaynak bulunamadı"),
                  value: h.not_found,
                  color: "var(--warning)",
                  onSelect: () => onOutcome("not_found"),
                },
                {
                  key: "error",
                  label: t("Hata"),
                  value: h.errors,
                  color: "var(--destructive)",
                  onSelect: () => onOutcome("error"),
                },
              ]}
            />
          ) : (
            <EmptyState description={t("Bu dönemde asistan çağrısı yok.")} />
          )}
        </ChartCard>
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
                    <Link to="/assistants/$assistantId" params={{ assistantId }} search={{ step: "try" }}>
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

      <div className="grid gap-5 xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <ChartCard
          id="as-topics"
          title={t("Ne soruluyor?")}
          takeaway={d.topics[0] ? t("En çok sorulan: “{{label}}”.", { label: d.topics[0].label }) : undefined}
          note={d.topics.length ? t("Kutunun alanı soru sayısı; amber çerçeve: cevapsız oranı yüksek.") : undefined}
        >
          {d.builtin ? (
            <EmptyState description={t("Yerleşik asistanda soru konuları hesaplanmaz.")} />
          ) : !d.topics_enabled ? (
            <EmptyState
              description={t("Soru konuları kapalı. Açınca en çok sorulan konular burada görünür.")}
              action={<QuestionInsightsToggle isOwner={isOwner} />}
            />
          ) : d.topics.length === 0 ? (
            <EmptyState description={t("Konular henüz hesaplanmadı; soru biriktikçe gece hesaplanır.")} />
          ) : (
            <TopicBlocks
              label={t("Konular")}
              blocks={d.topics.map((x, i) => ({
                key: `${i}-${x.label}`,
                label: x.label,
                count: x.questions,
                warn: x.questions > 0 && x.not_found / x.questions >= 0.25,
              }))}
            />
          )}
        </ChartCard>
        <ChartCard
          id="as-activity"
          title={t("Ne zaman kullanılıyor?")}
          takeaway={
            peak
              ? t("Yoğunluk {{days}} {{from}}:00–{{to}}:00.", {
                  days: peak.weekday ? t("hafta içi") : t("her gün"),
                  from: String(peak.from).padStart(2, "0"),
                  to: String(peak.from + 2).padStart(2, "0"),
                })
              : undefined
          }
        >
          {p ? <ActivityGrid cells={p.activity} /> : <LoadingSkeleton rows={3} />}
        </ChartCard>
      </div>

      <details className="group rounded-xl border border-dashed bg-card">
        <summary className="cursor-pointer list-none rounded-xl px-5 py-4 text-sm font-semibold outline-none focus-visible:ring-3 focus-visible:ring-ring/50">
          {t("Satır satır ayrıntılar")}{" "}
          <span className="font-normal text-muted-foreground">
            {t("memnuniyet nedenleri, eksik bilgi, soru konuları, günlük sağlık, hatalar")}
          </span>
        </summary>
        <div className="flex flex-col gap-4 border-t p-5">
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
                      to="/assistants/$assistantId"
                      params={{ assistantId }}
                      search={{ step: "try", tab: "candidates" }}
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
                  <Link to="/collections">{t("Doküman yükle")}</Link>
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
              reliability: d.reliability,
            }}
          />
        </div>
      </details>
    </div>
  )
}
