/** Analitik › Genel bakış, kurum görünümü (yeniden tasarım 2026-11-10; ADR-018, ADR-031): yalnızca grafik ve kart.
 * Üstte kurala dayalı "Bu dönem ne oldu?", dört gösterge, kanal kullanımı ve soru sonuçları, asistan sıralaması ve
 * bütçe gidişatı, konular ve yoğunluk. Satır satır kayıtlar (koşular, kişiler, anahtarlar, modeller, değer raporu)
 * Kayıtlar sayfasında; grafiklerden detaya inilir. */
import { useState } from "react"
import { useTranslation } from "react-i18next"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { useFormatSpend } from "@/lib/currency"
import { formatNumber, numberFormat } from "@/lib/format"
import { satisfactionRate } from "../health"
import { useAssistantHealth } from "../hooks/use-assistant-health"
import { useMonthUsage, usePatterns } from "../hooks/use-patterns"
import { useUsage } from "../hooks/use-usage"
import { useUsersUsage } from "../hooks/use-user-usage"
import { CHANNELS } from "../runs"
import { CHANNEL_COLORS, channelRows, channelTakeaway, monthBurn, outcomes, overviewInsights } from "../overview"
import { rangeFor, type RangeKey } from "../range"
import { ChartCard } from "./kit/chart-card"
import { Donut } from "./kit/donut"
import { InsightCards, type Insight } from "./kit/insight-cards"
import { KpiTile } from "./kit/kpi-tile"
import { RankBars } from "./kit/rank-bars"
import { TopicBlocks } from "./kit/topic-blocks"
import { ActivityGrid, BurnChart, ChannelChart, peakOf } from "./overview/charts"

export type OutcomeKind = "answered" | "not_found" | "error"
type Metric = "use" | "answered" | "satisfaction"

const percent = (v: number | null) =>
  v == null ? "—" : numberFormat({ style: "percent", maximumFractionDigits: 0 }).format(v)

function days(start: string, end: string): string[] {
  const out: string[] = []
  for (let d = new Date(`${start}T00:00:00`); d <= new Date(`${end}T00:00:00`); d.setDate(d.getDate() + 1)) {
    out.push(`${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`)
  }
  return out
}

export function TenantView({
  range,
  onAssistant,
  onOutcome,
  onRecords,
}: {
  range: RangeKey
  onAssistant: (slug: string) => void
  onOutcome: (kind: OutcomeKind) => void
  onRecords: () => void
}) {
  const { t } = useTranslation()
  const formatSpend = useFormatSpend()
  const usage = useUsage(range)
  const health = useAssistantHealth(range)
  const patterns = usePatterns(range)
  const users = useUsersUsage(range)
  const month = useMonthUsage()
  const [metric, setMetric] = useState<Metric>("use")
  if (usage.isPending || health.isPending) return <LoadingSkeleton rows={6} />
  if (usage.isError) return <ErrorState error={usage.error} onRetry={() => usage.refetch()} />
  if (health.isError) return <ErrorState error={health.error} onRetry={() => health.refetch()} />
  const u = usage.data
  const h = health.data
  const p = patterns.data
  const { start, end } = rangeFor(range)
  const o = outcomes(h.assistants)
  const channelLabel = (k: string) => t(CHANNELS[k] ?? k)

  const insights: Insight[] = overviewInsights(u, h, p, t).map((i) => ({
    ...i,
    action:
      i.id === "usage" && i.ref
        ? { label: t("Asistana bak"), onSelect: () => onAssistant(i.ref as string) }
        : i.id === "not_found"
          ? { label: t("Cevapsız sorular"), onSelect: () => onOutcome("not_found") }
          : i.id === "errors"
            ? { label: t("Hatalı çağrılar"), onSelect: () => onOutcome("error") }
            : undefined,
  }))

  const healthByDay = new Map<string, { runs: number; ok: number }>()
  for (const d of h.daily) {
    const cur = healthByDay.get(d.day) ?? { runs: 0, ok: 0 }
    healthByDay.set(d.day, { runs: cur.runs + d.runs, ok: cur.ok + d.runs - d.errors - d.not_found })
  }
  const okSpark = [...healthByDay.values()].map((d) => (d.runs ? d.ok / d.runs : 0))
  const active = users.data?.users.filter((x) => x.runs > 0).length
  const members = users.data?.members ?? 0
  const rate = satisfactionRate(h.assistants)
  const liked = h.assistants.reduce((n, a) => n + a.liked, 0)
  const disliked = h.assistants.reduce((n, a) => n + a.disliked, 0)
  const burn = month.data ? monthBurn(month.data, new Date()) : null

  const channel = p ? channelRows(p, days(start, end)) : null
  const channelTake = channel ? channelTakeaway(channel.keys, channel.rows, channelLabel, t) : null

  const ranked = [...h.assistants]
    .filter((a) => a.runs > 0)
    .map((a) => ({
      a,
      v:
        metric === "use"
          ? a.runs
          : metric === "answered"
            ? a.answered / a.runs
            : a.liked + a.disliked > 0
              ? a.liked / (a.liked + a.disliked)
              : 0,
    }))
    .sort((x, y) => y.v - x.v)
  const avg = metric === "use" ? 0 : ranked.reduce((s, r) => s + r.v, 0) / Math.max(1, ranked.length)
  const worst = ranked[ranked.length - 1]
  const rankTake =
    ranked.length === 0
      ? null
      : metric === "use"
        ? t("Çağrıların %{{p}} kadarı tek başına {{name}} üzerinden.", {
            name: ranked[0].a.name,
            p: Math.round((ranked[0].v / Math.max(1, o.runs)) * 100),
          })
        : ranked.length > 1 && worst.v < avg - 0.08
          ? t("{{name}} ortalamanın belirgin altında ({{v}}).", { name: worst.a.name, v: percent(worst.v) })
          : t("Asistanlar birbirine yakın; ortalama {{v}}.", { v: percent(avg) })

  const peak = p ? peakOf(p.activity) : null

  return (
    <div className="flex flex-col gap-6">
      <InsightCards items={insights} />

      <section aria-label={t("Özet göstergeler")} className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KpiTile
          label={t("Aktif kullanıcı")}
          value={active == null ? "—" : formatNumber(active)}
          hint={
            members > 0 && active != null
              ? t("{{members}} üyenin %{{p}} kadarı kullandı (benimseme)", {
                  members,
                  p: Math.round((active / members) * 100),
                })
              : t("Dönemde en az bir kez kullanan portal üyesi")
          }
        />
        <KpiTile
          label={t("Kaynaklı cevap oranı")}
          value={percent(o.runs ? o.answered / o.runs : null)}
          hint={t("{{n}} asistan çağrısından", { n: formatNumber(o.runs) })}
          spark={okSpark}
          onSelect={() => onOutcome("answered")}
        />
        <KpiTile
          label={t("Olumlu geri bildirim")}
          value={percent(rate)}
          hint={t("{{up}} beğeni · {{down}} beğenmeme", { up: liked, down: disliked })}
        />
        <KpiTile
          label={t("Harcama (bu ay)")}
          value={formatSpend(u.month_spend)}
          delta={
            u.monthly_budget
              ? {
                  text: t("bütçe %{{p}} dolu", { p: Math.round((u.month_spend / u.monthly_budget) * 100) }),
                  tone: u.month_spend >= u.monthly_budget * 0.9 ? "bad" : "neutral",
                }
              : undefined
          }
          hint={burn ? t("Ay sonu tahmini {{p}}", { p: formatSpend(burn.projected) }) : undefined}
          spark={u.daily.map((d) => d.metrics.spend)}
        />
      </section>

      <div className="grid gap-5 xl:grid-cols-[minmax(0,5fr)_minmax(0,3fr)]">
        <ChartCard
          id="ov-channels"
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
          id="ov-outcome"
          title={t("Sorular nasıl sonuçlandı?")}
          takeaway={
            o.runs
              ? t("Her 100 sorudan {{n}} tanesi kaynaklı cevap aldı.", { n: Math.round((o.answered / o.runs) * 100) })
              : undefined
          }
          footnote={t("Bir satıra tıkla: o sonuçtaki soruların konuları ve asistanları açılır.")}
        >
          {o.runs ? (
            <Donut
              label={t("Soru sonuçları")}
              center={percent(o.answered / o.runs)}
              centerLabel={t("cevaplandı")}
              highlight={o.notFound / o.runs >= 0.1 ? "not_found" : undefined}
              slices={[
                {
                  key: "answered",
                  label: t("Cevaplandı"),
                  value: o.answered,
                  color: "var(--success)",
                  onSelect: () => onOutcome("answered"),
                },
                {
                  key: "not_found",
                  label: t("Kaynak bulunamadı"),
                  value: o.notFound,
                  color: "var(--warning)",
                  onSelect: () => onOutcome("not_found"),
                },
                {
                  key: "error",
                  label: t("Hata"),
                  value: o.errors,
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

      <div className="grid gap-5 xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <ChartCard
          id="ov-assistants"
          title={t("Asistanlar")}
          takeaway={rankTake}
          actions={
            <div role="group" aria-label={t("Ölçü")} className="flex gap-0.5 rounded-lg bg-muted p-1">
              {(
                [
                  ["use", t("Kullanım")],
                  ["answered", t("Kaynaklı cevap")],
                  ["satisfaction", t("Memnuniyet")],
                ] as const
              ).map(([k, l]) => (
                <button
                  key={k}
                  type="button"
                  aria-pressed={metric === k}
                  onClick={() => setMetric(k)}
                  className={
                    metric === k
                      ? "rounded-md bg-card px-3 py-1 text-[13px] font-semibold shadow-xs"
                      : "rounded-md px-3 py-1 text-[13px] text-muted-foreground hover:text-foreground"
                  }
                >
                  {l}
                </button>
              ))}
            </div>
          }
          footnote={t("Amber: ortalamanın belirgin altında. Bir asistana tıkla: aynı ekran o asistan için açılır.")}
        >
          {ranked.length ? (
            <RankBars
              label={t("Asistanlar")}
              max={metric === "use" ? undefined : 1}
              rows={ranked.slice(0, 8).map(({ a, v }) => ({
                key: a.slug,
                label: a.name,
                value: v,
                display: metric === "use" ? formatNumber(v) : percent(v),
                low: metric !== "use" && ranked.length > 1 && v < avg - 0.08,
                onSelect: () => onAssistant(a.slug),
              }))}
            />
          ) : (
            <EmptyState description={t("Bu dönemde asistan çağrısı yok.")} />
          )}
        </ChartCard>

        <ChartCard
          id="ov-budget"
          title={t("Bütçe gidişatı · bu ay")}
          takeaway={
            burn
              ? burn.budget
                ? t("Ay sonu tahmini {{p}} (bütçenin %{{r}}).", {
                    p: formatSpend(burn.projected),
                    r: Math.round((burn.projected / burn.budget) * 100),
                  })
                : t("Ay sonu tahmini {{p}}; aylık bütçe tanımlı değil.", { p: formatSpend(burn.projected) })
              : undefined
          }
          note={t("Kesik çizgi bugünkü hızla tahmin.")}
        >
          {burn ? (
            <BurnChart {...burn} format={formatSpend} />
          ) : month.isError ? (
            <ErrorState error={month.error} onRetry={() => month.refetch()} />
          ) : (
            <LoadingSkeleton rows={3} />
          )}
        </ChartCard>
      </div>

      <div className="grid gap-5 xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <ChartCard
          id="ov-topics"
          title={t("Ne soruluyor?")}
          takeaway={
            p?.topics[0]
              ? t("En çok sorulan: “{{label}}” ({{name}}).", {
                  label: p.topics[0].label,
                  name: p.topics[0].assistant_name,
                })
              : undefined
          }
          note={p?.topics.length ? t("Kutunun alanı soru sayısı; amber çerçeve: cevapsız oranı yüksek.") : undefined}
        >
          {!p ? (
            <LoadingSkeleton rows={3} />
          ) : !p.topics_enabled ? (
            <EmptyState
              description={t(
                "Soru konuları kapalı. Ayarlar › Asistanlar'dan açınca en çok sorulan konular burada görünür."
              )}
            />
          ) : p.topics.length === 0 ? (
            <EmptyState description={t("Konular henüz hesaplanmadı; soru biriktikçe gece hesaplanır.")} />
          ) : (
            <TopicBlocks
              label={t("Konular")}
              blocks={p.topics.map((x, i) => ({
                key: `${x.assistant_slug}-${i}`,
                label: x.label,
                count: x.questions,
                meta: t("{{n}} soru · {{name}}", { n: x.questions, name: x.assistant_name }),
                warn: x.questions > 0 && x.not_found / x.questions >= 0.25,
                onSelect: () => onAssistant(x.assistant_slug),
              }))}
            />
          )}
        </ChartCard>

        <ChartCard
          id="ov-activity"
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
          note={peak ? t("Model kapasitesi bu saatlere göre planlanmalı.") : undefined}
        >
          {p ? <ActivityGrid cells={p.activity} /> : <LoadingSkeleton rows={3} />}
        </ChartCard>
      </div>

      <section
        aria-labelledby="ov-records"
        className="flex flex-wrap items-center gap-x-5 gap-y-2 rounded-xl border border-dashed bg-card px-5 py-4"
      >
        <h2 id="ov-records" className="text-sm font-semibold">
          {t("Satır satır kayıtlar")}
        </h2>
        <span className="text-[13px] text-muted-foreground">
          {t("Koşular, kişiler, API anahtarları, modeller, değer raporu ve sağlık ayrıntısı.")}
        </span>
        <button
          type="button"
          onClick={onRecords}
          className="rounded-sm text-sm font-semibold text-primary outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
        >
          {t("Kayıtları aç")} →
        </button>
      </section>
    </div>
  )
}
