import { useState } from "react"
import { ArrowRightIcon, ChevronDownIcon, XIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { Area, AreaChart, ResponsiveContainer, Tooltip, XAxis } from "recharts"
import { cn } from "cn"

import { Button } from "@/components/ui/button"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { useFormatSpend } from "@/lib/currency"
import { dateFormat, numberFormat } from "@/lib/format"
import { k } from "@/lib/i18n"
import { formatCompact } from "../metrics"
import type { NamedUsage, UsageDay } from "../types"

export type ExplorerTab = "asistanlar" | "anahtarlar" | "modeller"

const TABS: { value: ExplorerTab; label: string; empty: string }[] = [
  { value: "asistanlar", label: k("Asistanlar"), empty: k("Bu dönemde asistan çağrısı yok.") },
  { value: "anahtarlar", label: k("API anahtarları"), empty: k("Bu dönemde anahtar kullanımı yok.") },
  { value: "modeller", label: k("Modeller"), empty: k("Bu dönemde model çağrısı yok.") },
]
const VISIBLE = 6
const pct = (v: number) => numberFormat({ style: "percent", maximumFractionDigits: 0 }).format(v)

/**
 * Kırılım gezgini (Analitik): asistan / API anahtarı / model için ortak şablon. Sıralı liste, pay çubuğu, token,
 * harcama; ilk 6, "Tümünü göster". Satıra tıklanınca: asistan → asistan görünümü (`onAssistant`); anahtar / model →
 * sekmenin içinde günlük istek ayrıntısı.
 */
export function EntityExplorer({
  assistants,
  keys,
  models,
  daily,
  tab,
  onTab,
  onAssistant,
}: {
  assistants: NamedUsage[]
  keys: NamedUsage[]
  models: NamedUsage[]
  daily: UsageDay[]
  tab: ExplorerTab
  onTab: (tab: ExplorerTab) => void
  onAssistant: (slug: string) => void
}) {
  const { t } = useTranslation()
  const lists: Record<ExplorerTab, NamedUsage[]> = { asistanlar: assistants, anahtarlar: keys, modeller: models }
  return (
    <section aria-labelledby="kirilim-baslik" className="flex flex-col gap-4 rounded-xl border bg-card p-5 shadow-xs">
      <Tabs value={tab} onValueChange={(v) => onTab(v as ExplorerTab)} className="gap-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 id="kirilim-baslik" className="text-base font-semibold">
            {t("Kırılım")}
          </h2>
          <TabsList>
            {TABS.map((tb) => (
              <TabsTrigger key={tb.value} value={tb.value}>
                {t(tb.label)}
                <span className="ml-1 text-muted-foreground tabular-nums">{lists[tb.value].length}</span>
              </TabsTrigger>
            ))}
          </TabsList>
        </div>
        {TABS.map((tb) => (
          <TabsContent key={tb.value} value={tb.value}>
            <EntityList
              kind={tb.value}
              items={lists[tb.value]}
              empty={t(tb.empty)}
              daily={daily}
              onAssistant={onAssistant}
            />
          </TabsContent>
        ))}
      </Tabs>
    </section>
  )
}

function EntityList({
  kind,
  items,
  empty,
  daily,
  onAssistant,
}: {
  kind: ExplorerTab
  items: NamedUsage[]
  empty: string
  daily: UsageDay[]
  onAssistant: (slug: string) => void
}) {
  const { t } = useTranslation()
  const formatSpend = useFormatSpend()
  const [all, setAll] = useState(false)
  const [selected, setSelected] = useState<string | null>(null)
  if (items.length === 0) return <p className="text-sm text-muted-foreground">{empty}</p>
  const total = items.reduce((n, i) => n + i.metrics.requests, 0) || 1
  const max = Math.max(1, ...items.map((i) => i.metrics.requests))
  const shown = all ? items : items.slice(0, VISIBLE)
  const active = items.find((i) => i.name === selected)
  return (
    <div className="flex flex-col gap-3">
      <ul className="flex flex-col">
        {shown.map((it) => {
          const name = it.name || t("Diğer (araç çağrısı, başarısız istek)")
          const isSelected = selected === it.name
          const canOpen = kind !== "asistanlar" || !!it.ref
          return (
            <li key={`${it.kind}-${it.name}`}>
              <button
                type="button"
                disabled={!canOpen}
                aria-expanded={kind === "asistanlar" ? undefined : isSelected}
                onClick={() =>
                  kind === "asistanlar" ? it.ref && onAssistant(it.ref) : setSelected(isSelected ? null : it.name)
                }
                className={cn(
                  "group flex w-full flex-col gap-1.5 rounded-md px-2 py-2 text-left outline-none hover:bg-accent/60 focus-visible:ring-3 focus-visible:ring-ring/50 disabled:cursor-default disabled:hover:bg-transparent",
                  isSelected && "bg-accent"
                )}
              >
                <span className="flex items-baseline justify-between gap-3 text-sm">
                  <span className="flex min-w-0 items-center gap-1.5">
                    <span className="truncate font-medium">{name}</span>
                    {canOpen && (
                      <ArrowRightIcon
                        aria-hidden
                        className="size-3.5 shrink-0 text-muted-foreground opacity-0 transition-opacity group-hover:opacity-100"
                      />
                    )}
                  </span>
                  <span className="shrink-0 text-[13px] text-muted-foreground tabular-nums">
                    {pct(it.metrics.requests / total)} · {formatCompact(it.metrics.requests)} {t("istek")} ·{" "}
                    {formatCompact(it.metrics.tokens)} {t("token")}
                    {it.metrics.spend > 0 && ` · ${formatSpend(it.metrics.spend)}`}
                  </span>
                </span>
                <span className="block h-1.5 overflow-hidden rounded-full bg-muted">
                  <span
                    className="block h-full rounded-full bg-chart-1"
                    style={{ width: `${Math.max(2, (it.metrics.requests / max) * 100)}%` }}
                  />
                </span>
              </button>
            </li>
          )
        })}
      </ul>
      {items.length > VISIBLE && (
        <Button variant="ghost" size="sm" className="self-start" onClick={() => setAll((v) => !v)}>
          <ChevronDownIcon aria-hidden className={cn("transition-transform", all && "rotate-180")} />
          {all ? t("Daha az göster") : t("Tümünü göster ({{count}})", { count: items.length })}
        </Button>
      )}
      {active && kind !== "asistanlar" && (
        <EntityDetail
          item={active}
          share={active.metrics.requests / total}
          series={daily.map((d) => ({
            day: d.day,
            requests: (kind === "anahtarlar" ? d.by_key?.[active.name] : d.by_model[active.name]) ?? 0,
          }))}
          onClose={() => setSelected(null)}
        />
      )}
    </div>
  )
}

function EntityDetail({
  item,
  share,
  series,
  onClose,
}: {
  item: NamedUsage
  share: number
  series: { day: string; requests: number }[]
  onClose: () => void
}) {
  const { t } = useTranslation()
  const formatSpend = useFormatSpend()
  const short = dateFormat({ day: "numeric", month: "short" })
  const active = series.filter((s) => s.requests > 0).length
  const m = item.metrics
  return (
    <div className="flex flex-col gap-3 rounded-lg border bg-background p-4" aria-live="polite">
      <div className="flex items-start justify-between gap-3">
        <div className="flex min-w-0 flex-col">
          <span className="truncate text-sm font-semibold">{item.name}</span>
          <span className="text-xs text-muted-foreground">
            {t("Kurumun isteklerinin {{share}}'i · {{days}} gün etkin", { share: pct(share), days: active })}
          </span>
        </div>
        <Button variant="ghost" size="icon" className="size-7" aria-label={t("Ayrıntıyı kapat")} onClick={onClose}>
          <XIcon aria-hidden />
        </Button>
      </div>
      <dl className="grid grid-cols-2 gap-3 text-sm sm:grid-cols-4">
        {[
          [t("İstek"), formatCompact(m.requests)],
          [t("Token"), formatCompact(m.tokens)],
          [t("Harcama"), formatSpend(m.spend)],
          [t("Hatalı"), m.requests ? pct(m.failed / m.requests) : "—"],
        ].map(([label, value]) => (
          <div key={label} className="flex flex-col">
            <dt className="text-xs text-muted-foreground">{label}</dt>
            <dd className="font-medium tabular-nums">{value}</dd>
          </div>
        ))}
      </dl>
      <div className="h-24" role="img" aria-label={t("{{name}} günlük istek", { name: item.name })}>
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={series} margin={{ top: 4, right: 0, left: 0, bottom: 0 }}>
            <XAxis dataKey="day" hide />
            <Tooltip
              labelFormatter={(d) => short.format(new Date(`${String(d)}T00:00:00`))}
              formatter={(v) => [formatCompact(Number(v)), t("İstek")]}
              contentStyle={{
                background: "var(--popover)",
                border: "1px solid var(--border)",
                borderRadius: 8,
                fontSize: 12,
              }}
            />
            <Area
              type="monotone"
              dataKey="requests"
              stroke="var(--chart-2)"
              fill="var(--chart-2)"
              fillOpacity={0.2}
              strokeWidth={2}
              isAnimationActive={false}
            />
          </AreaChart>
        </ResponsiveContainer>
      </div>
    </div>
  )
}
