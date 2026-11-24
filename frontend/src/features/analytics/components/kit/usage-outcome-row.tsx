import { useTranslation } from "react-i18next"

import { EmptyState } from "@/components/shared/empty-state"
import { formatPercent } from "@/lib/format"
import { CHANNEL_COLORS, type channelRows } from "../../overview"
import { lookup } from "@/lib/lookup"
import type { UsagePatterns } from "../../types"
import { ChannelChart } from "@/features/analytics/components/overview/charts-parts"
import { ChartCard } from "./chart-card"
import { Donut } from "./donut"

export type OutcomeKind = "answered" | "not_found" | "error"

/** Dönemin soru sonuçları (kurum ya da tek asistan). */
export interface OutcomeCounts {
  runs: number
  answered: number
  notFound: number
  errors: number
}

/**
 * Kurum ve asistan görünümünün ortak gövdesi: "Kullanım nereden geliyor?" (kanal çizgisi) ve "Sorular nasıl
 * sonuçlandı?" (halka). İki görünüm yalnızca veri kaynağıyla ayrışır (DZ5 adım 9).
 */
export function UsageOutcomeRow({
  idPrefix,
  channel,
  channelTake,
  channelLabel,
  events,
  outcome,
  outcomeFootnote,
  onOutcome,
}: {
  idPrefix: string
  channel: ReturnType<typeof channelRows> | null
  channelTake: string | null
  channelLabel: (key: string) => string
  events: UsagePatterns["events"]
  outcome: OutcomeCounts | null
  outcomeFootnote: string
  onOutcome: (kind: OutcomeKind) => void
}) {
  const { t } = useTranslation()
  const o = outcome
  return (
    <div className="grid gap-5 xl:grid-cols-[minmax(0,5fr)_minmax(0,3fr)]">
      <ChartCard
        id={`${idPrefix}-channels`}
        title={t("Kullanım nereden geliyor?")}
        takeaway={channelTake}
        legend={channel?.keys.map((k) => ({
          label: channelLabel(k),
          color: lookup(CHANNEL_COLORS, k) ?? "var(--muted-foreground)",
        }))}
        footnote={t("Asistan çağrıları; kesik çizgi asistan yayını.")}
      >
        {channel && channel.keys.length > 0 ? (
          <ChannelChart rows={channel.rows} keys={channel.keys} label={channelLabel} events={events} />
        ) : (
          <EmptyState description={t("Bu dönemde asistan çağrısı yok.")} />
        )}
      </ChartCard>

      <ChartCard
        id={`${idPrefix}-outcome`}
        title={t("Sorular nasıl sonuçlandı?")}
        takeaway={
          o?.runs
            ? t("Her 100 sorudan {{n}} tanesi kaynaklı cevap aldı.", { n: Math.round((o.answered / o.runs) * 100) })
            : undefined
        }
        footnote={outcomeFootnote}
      >
        {o?.runs ? (
          <Donut
            label={t("Soru sonuçları")}
            center={formatPercent(o.answered / o.runs)}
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
  )
}
