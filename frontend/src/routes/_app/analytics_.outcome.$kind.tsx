import { Link, createFileRoute, useNavigate } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"
import { z } from "zod"
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { PageHeader } from "@/components/shared/page-header"
import { Button } from "@/components/ui/button"
import { useMe } from "@/features/auth/hooks/use-me"
import { ChartTooltip } from "@/features/analytics/components/chart-tooltip"
import { ChartCard } from "@/features/analytics/components/kit/chart-card"
import { DrillHeader } from "@/features/analytics/components/kit/drill-header"
import { RankBars } from "@/features/analytics/components/kit/rank-bars"
import { useAssistantHealth } from "@/features/analytics/hooks/use-assistant-health"
import { usePatterns } from "@/features/analytics/hooks/use-patterns"
import { RANGES, rangeFor, type RangeKey } from "@/features/analytics/range"
import { useDocumentTitle } from "@/hooks/use-document-title"
import { dateFormat, formatNumber, numberFormat } from "@/lib/format"
import { k } from "@/lib/i18n"
import { can } from "@/lib/permissions"

const KINDS = ["answered", "not_found", "error"] as const
type Kind = (typeof KINDS)[number]

const searchSchema = z.object({
  range: z
    .enum(RANGES.map((r) => r.key) as [RangeKey, ...RangeKey[]])
    .optional()
    .catch(undefined),
  assistant: z.string().max(80).optional().catch(undefined),
})

export const Route = createFileRoute("/_app/analytics_/outcome/$kind")({
  validateSearch: searchSchema,
  component: OutcomePage,
})

const LABELS: Record<Kind, { chip: string; color: string }> = {
  answered: { chip: k("Sonuç: cevaplandı"), color: "var(--success)" },
  not_found: { chip: k("Sonuç: kaynak bulunamadı"), color: "var(--warning)" },
  error: { chip: k("Sonuç: hata"), color: "var(--destructive)" },
}
const CATEGORIES: Record<string, string> = {
  limit: k("Kısıt"),
  guard: k("Koruma"),
  context: k("Bağlam sınırı"),
  timeout: k("Zaman aşımı"),
  model: k("Model"),
  search: k("Arama"),
  internal: k("İç hata"),
}
const percent = (v: number | null) =>
  v == null ? "—" : numberFormat({ style: "percent", maximumFractionDigits: 0 }).format(v)

/** Analitik › soru sonucu detayı (yeniden tasarım, seviye 2–3): seçilen sonucun (cevaplandı / kaynak bulunamadı /
 * hata) asistana göre oranı, zamanla değişimi, konu (ya da hata türü) kırılımı; en altta konuların temsilci soruları
 * (maskeli, kimin sorduğu yok) ve koşu izine bağlantı. Kurum yöneticisine. */
function OutcomePage() {
  const { t } = useTranslation()
  const params = Route.useParams()
  const kind: Kind = (KINDS as readonly string[]).includes(params.kind) ? (params.kind as Kind) : "not_found"
  useDocumentTitle(t("Soru sonucu"))
  const me = useMe()
  const canManage = can(me, "analytics.view")
  const search = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  const range = search.range ?? "30d"
  const health = useAssistantHealth(range, canManage)
  const patterns = usePatterns(range, search.assistant)
  const { start, end } = rangeFor(range)
  const short = dateFormat({ day: "numeric", month: "short" })
  if (!canManage) {
    return (
      <>
        <PageHeader title={t("Soru sonucu")} />
        <EmptyState description={t("Kullanım ve harcama bilgisini kurum yöneticileri görür.")} />
      </>
    )
  }
  if (health.isPending) return <LoadingSkeleton rows={6} />
  if (health.isError) return <ErrorState error={health.error} onRetry={() => health.refetch()} />
  const rows = health.data.assistants.filter((a) => !search.assistant || a.slug === search.assistant)
  const pick = (a: { answered: number; not_found: number; errors: number }) =>
    kind === "answered" ? a.answered : kind === "not_found" ? a.not_found : a.errors
  const total = rows.reduce((s, a) => s + a.runs, 0)
  const count = rows.reduce((s, a) => s + pick(a), 0)
  const name = rows.find((a) => a.slug === search.assistant)?.name
  const byDay = new Map<string, { runs: number; n: number }>()
  for (const d of health.data.daily) {
    if (search.assistant && d.slug !== search.assistant) continue
    const cur = byDay.get(d.day) ?? { runs: 0, n: 0 }
    const n = kind === "not_found" ? d.not_found : kind === "error" ? d.errors : d.runs - d.errors - d.not_found
    byDay.set(d.day, { runs: cur.runs + d.runs, n: cur.n + n })
  }
  const trend = [...byDay.entries()]
    .sort(([a], [b]) => a.localeCompare(b))
    .map(([day, v]) => ({ day, rate: v.runs ? Math.round((v.n / v.runs) * 1000) / 10 : 0 }))
  const half = Math.floor(trend.length / 2)
  const avg = (xs: typeof trend) => xs.reduce((s, x) => s + x.rate, 0) / Math.max(1, xs.length)
  const first = avg(trend.slice(0, half))
  const second = avg(trend.slice(half))
  const ranked = rows
    .filter((a) => a.runs > 0)
    .map((a) => ({ a, v: pick(a) / a.runs }))
    .sort((x, y) => y.v - x.v)
  const categories = Object.entries(
    rows.reduce<Record<string, number>>((acc, a) => {
      for (const [c, n] of Object.entries(a.errors_by_category)) acc[c] = (acc[c] ?? 0) + n
      return acc
    }, {})
  ).sort((x, y) => y[1] - x[1])
  const topics = [...(patterns.data?.topics ?? [])]
    .filter((x) => (kind === "not_found" ? x.not_found > 0 : true))
    .sort((a, b) => (kind === "not_found" ? b.not_found - a.not_found : b.questions - a.questions))
  const topicTotal = topics.reduce((s, x) => s + (kind === "not_found" ? x.not_found : x.questions), 0)

  const titles: Record<Kind, string> = {
    answered: t("{{n}} soru kaynaklı cevap aldı", { n: formatNumber(count) }),
    not_found: t("{{n}} soru kaynak bulamadı", { n: formatNumber(count) }),
    error: t("{{n}} çağrı hatayla bitti", { n: formatNumber(count) }),
  }
  return (
    <div className="flex flex-col gap-6">
      <DrillHeader
        crumbs={[
          {
            label: t("Genel bakış"),
            onSelect: () => void navigate({ to: "/analytics", search: { range, assistant: search.assistant } }),
          },
          { label: t("Sorular nasıl sonuçlandı?") },
        ]}
        title={titles[kind]}
        subtitle={t("{{range}} · {{scope}} · asistan çağrılarının {{p}} kadarı", {
          range: t(RANGES.find((r) => r.key === range)?.label ?? ""),
          scope: name ?? t("tüm kurum"),
          p: percent(total ? count / total : null),
        })}
        chips={[
          {
            key: "kind",
            label: t(LABELS[kind].chip),
            onRemove: () => void navigate({ to: "/analytics", search: { range, assistant: search.assistant } }),
          },
          ...(search.assistant
            ? [
                {
                  key: "assistant",
                  label: name ?? search.assistant,
                  onRemove: () => void navigate({ search: (cur) => ({ ...cur, assistant: undefined }) }),
                },
              ]
            : []),
        ]}
      />

      <div className="grid gap-5 xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        {kind === "error" ? (
          <ChartCard
            id="oc-cats"
            title={t("Hangi tür hatalar?")}
            takeaway={
              categories[0] && count
                ? t("{{cat}} hataların {{p}} kadarı.", {
                    cat: t(CATEGORIES[categories[0][0]] ?? categories[0][0]),
                    p: percent(categories[0][1] / count),
                  })
                : undefined
            }
          >
            {categories.length ? (
              <RankBars
                label={t("Hata türleri")}
                color="var(--destructive)"
                rows={categories.map(([c, n]) => ({
                  key: c,
                  label: t(CATEGORIES[c] ?? c),
                  value: n,
                  display: formatNumber(n),
                }))}
              />
            ) : (
              <EmptyState description={t("Bu dönemde hata yok.")} />
            )}
          </ChartCard>
        ) : (
          <ChartCard
            id="oc-topics"
            title={t("Hangi konularda?")}
            takeaway={
              topics[0] && topicTotal
                ? t("“{{label}}” bu sonucun {{p}} kadarı.", {
                    label: topics[0].label,
                    p: percent((kind === "not_found" ? topics[0].not_found : topics[0].questions) / topicTotal),
                  })
                : undefined
            }
            note={
              kind === "not_found" && topics[0]
                ? t("Bu konunun belgeleri bağlı koleksiyonlarda olmayabilir.")
                : undefined
            }
          >
            {!patterns.data ? (
              <LoadingSkeleton rows={3} />
            ) : !patterns.data.topics_enabled ? (
              <EmptyState
                description={t("Soru konuları kapalı. Ayarlar › Asistanlar'dan açınca konu kırılımı burada görünür.")}
              />
            ) : topics.length === 0 ? (
              <EmptyState description={t("Konular henüz hesaplanmadı; soru biriktikçe gece hesaplanır.")} />
            ) : (
              <RankBars
                label={t("Konular")}
                color={LABELS[kind].color}
                rows={topics.slice(0, 8).map((x, i) => ({
                  key: `${x.assistant_slug}-${i}`,
                  label: x.label,
                  value: kind === "not_found" ? x.not_found : x.questions,
                  display: formatNumber(kind === "not_found" ? x.not_found : x.questions),
                }))}
              />
            )}
          </ChartCard>
        )}

        <ChartCard
          id="oc-trend"
          title={t("Zamanla")}
          takeaway={
            trend.length >= 4 && Math.abs(second - first) >= 2
              ? second < first
                ? t("Oran dönemin ikinci yarısında düştü (%{{a}} → %{{b}}).", {
                    a: first.toFixed(1),
                    b: second.toFixed(1),
                  })
                : t("Oran dönemin ikinci yarısında arttı (%{{a}} → %{{b}}).", {
                    a: first.toFixed(1),
                    b: second.toFixed(1),
                  })
              : t("Oran dönem boyunca yatay.")
          }
        >
          {trend.length ? (
            <div className="h-48" role="img" aria-label={t("Günlük oran grafiği")}>
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={trend} margin={{ top: 8, right: 8, left: -16, bottom: 0 }}>
                  <CartesianGrid stroke="var(--border)" strokeDasharray="3 3" vertical={false} />
                  <XAxis
                    dataKey="day"
                    tickFormatter={(d: string) => short.format(new Date(`${d}T00:00:00`))}
                    tick={{ fill: "var(--muted-foreground)", fontSize: 12 }}
                    axisLine={false}
                    tickLine={false}
                    minTickGap={24}
                  />
                  <YAxis
                    tickFormatter={(v: number) => `%${v}`}
                    tick={{ fill: "var(--muted-foreground)", fontSize: 12 }}
                    axisLine={false}
                    tickLine={false}
                  />
                  <Tooltip content={(p) => <ChartTooltip {...p} unit="%" />} />
                  <Line
                    type="monotone"
                    dataKey="rate"
                    name={t("Oran")}
                    stroke={LABELS[kind].color}
                    strokeWidth={2.5}
                    dot={false}
                    isAnimationActive={false}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <EmptyState description={t("Bu dönemde asistan çağrısı yok.")} />
          )}
          {!search.assistant && ranked.length > 1 && (
            <div className="flex flex-col gap-2 border-t pt-3">
              <span className="text-[13px] text-muted-foreground">{t("Asistana göre oran")}</span>
              <RankBars
                label={t("Asistana göre oran")}
                max={1}
                color={LABELS[kind].color}
                rows={ranked.slice(0, 6).map(({ a, v }) => ({
                  key: a.slug,
                  label: a.name,
                  value: v,
                  display: percent(v),
                  onSelect: () => void navigate({ search: (cur) => ({ ...cur, assistant: a.slug }) }),
                }))}
              />
            </div>
          )}
        </ChartCard>
      </div>

      <section aria-labelledby="oc-rows" className="flex flex-col gap-3 rounded-xl border bg-card p-5 shadow-xs">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div className="flex flex-col gap-0.5">
            <span className="font-mono text-[11px] tracking-widest text-muted-foreground uppercase">
              {t("3. seviye · kayıtlar")}
            </span>
            <h2 id="oc-rows" className="text-base font-semibold">
              {kind === "error" ? t("Hatalı koşular") : t("Konuların temsilci soruları")}
            </h2>
            <p className="text-[13px] text-muted-foreground">
              {kind === "error"
                ? t("Koşu izinde adımlar ve hata kodu; soru ve cevap içeriği yok.")
                : t("Kişisel veri maskeli; kimin sorduğu gösterilmez.")}
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button asChild variant="outline">
              <Link to="/analytics/runs" search={{ range, outcome: kind, assistant: search.assistant }}>
                {t("Koşuları aç")}
              </Link>
            </Button>
            {kind === "not_found" && (
              <Button asChild>
                <Link to="/collections">{t("Koleksiyona belge ekle")}</Link>
              </Button>
            )}
          </div>
        </div>
        {kind !== "error" && topics.length > 0 && (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[40rem] text-[13px]">
              <thead>
                <tr className="border-b text-left text-muted-foreground">
                  <th className="px-2.5 py-2 font-medium">{t("Temsilci soru")}</th>
                  <th className="px-2.5 py-2 font-medium">{t("Asistan")}</th>
                  <th className="px-2.5 py-2 text-right font-medium">{t("Soru")}</th>
                  <th className="px-2.5 py-2 text-right font-medium">{t("Kaynaksız")}</th>
                  <th className="px-2.5 py-2 text-right font-medium">{t("Kişi")}</th>
                </tr>
              </thead>
              <tbody>
                {topics.slice(0, 20).map((x, i) => (
                  <tr key={`${x.assistant_slug}-${i}`} className="border-b last:border-0">
                    <td className="px-2.5 py-2.5">{x.label}</td>
                    <td className="px-2.5 py-2.5 text-muted-foreground">{x.assistant_name}</td>
                    <td className="px-2.5 py-2.5 text-right font-semibold tabular-nums">{formatNumber(x.questions)}</td>
                    <td className="px-2.5 py-2.5 text-right tabular-nums">{formatNumber(x.not_found)}</td>
                    <td className="px-2.5 py-2.5 text-right tabular-nums">{formatNumber(x.people)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <p className="text-xs text-muted-foreground">{t("Dönem {{start}} – {{end}}.", { start, end })}</p>
      </section>
    </div>
  )
}
