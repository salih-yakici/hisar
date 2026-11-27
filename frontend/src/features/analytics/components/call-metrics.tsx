/** Sesli görüşme hız ölçüleri, sade dille: aşama tablosu (ana ekran — ortalama, p50, p95, görüşme başına toplam),
 * p50 / p95 açıklaması (ⓘ, üzerine gelince ya da odakta) ve görüşme detayının "Konuşma ölçüleri" bölümü (konuşma payı,
 * bekleme, servis süreleri, bekleme kırılımı). Her hücre kendi satırının adındaki ölçüyü gösterir: "İlk ses" ile
 * "Seslendirmenin tamamı" ayrı, bekleme aşama toplamı değil (GA). Renk tek başına anlam taşımaz. Veri çekmez. */
import type { ReactNode } from "react"
import { InfoIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { cn } from "cn"

import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from "@/components/ui/tooltip"
import { formatNumber, numberFormat, formatPercent } from "@/lib/format"
import { LATENCY_TARGET_MS, formatSeconds } from "../calls"
import type { VoiceCallDetail, VoiceCallStats } from "../types"

const STAGE_KEYS = ["stt", "llm", "tts"] as const
type Stage = (typeof STAGE_KEYS)[number]
const STAGE_COLOR: Record<Stage, string> = { stt: "var(--chart-2)", llm: "var(--chart-1)", tts: "var(--voice)" }
const sec = (v: number | null | undefined) =>
  v == null ? "—" : `${numberFormat({ maximumFractionDigits: 2 }).format(v / 1000)} sn`
const ms = (v: number | null | undefined) => (v == null ? "—" : `${formatNumber(v)} ms`)
const NONE = "—"

function useStageNames() {
  const { t } = useTranslation()
  return {
    stt: { name: t("Sesi yazıya dökme"), tag: "STT" },
    llm: { name: t("Cevabın ilk parçası"), tag: "LLM" },
    tts: { name: t("İlk ses"), tag: "TTS" },
  } satisfies Record<Stage, { name: string; tag: string }>
}

/** Bilgi ipucu: klavyeyle odaklanabilir düğme; açıklama ekran okuyucuya da düğmenin adıyla gider. */
export function InfoTip({ label, children }: { label: string; children: ReactNode }) {
  return (
    <TooltipProvider>
      <Tooltip>
        <TooltipTrigger asChild>
          <button
            type="button"
            aria-label={label}
            className="inline-flex size-5 items-center justify-center rounded-full text-muted-foreground outline-none hover:text-foreground focus-visible:ring-3 focus-visible:ring-ring/50"
          >
            <InfoIcon aria-hidden className="size-3.5" />
          </button>
        </TooltipTrigger>
        <TooltipContent className="max-w-72 leading-relaxed">{children}</TooltipContent>
      </Tooltip>
    </TooltipProvider>
  )
}

export function PercentileTip({ which }: { which: "p50" | "p95" }) {
  const { t } = useTranslation()
  return which === "p50" ? (
    <InfoTip label={t("p50 nedir?")}>
      {t(
        "p50 (ortanca): yanıtların yarısı bundan hızlı, yarısı yavaş geldi. Tek tük çok yavaş yanıttan etkilenmez; tipik deneyimi gösterir."
      )}
    </InfoTip>
  ) : (
    <InfoTip label={t("p95 nedir?")}>
      {t(
        "p95: 100 yanıttan 95'i bundan hızlı geldi; en yavaş %5 bunun üstünde. Kullanıcının arada bir yaşadığı yavaşlığı gösterir."
      )}
    </InfoTip>
  )
}

/** Ana ekran: aşama başına ortalama, p50, p95 ve görüşme başına ortalama toplam süre. */
export function StageTable({ stats }: { stats: VoiceCallStats }) {
  const { t } = useTranslation()
  const names = useStageNames()
  const avg: Record<Stage, number | null> = { stt: stats.avg_stt_ms, llm: stats.avg_llm_ms, tts: stats.avg_tts_ms }
  const totals = stats.avg_totals ?? {}
  const th = "px-2 py-1.5 text-right text-xs font-medium text-muted-foreground"
  const td = "px-2 py-1.5 text-right tabular-nums"
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[460px] text-label">
        <caption className="sr-only">{t("Aşama başına süreler")}</caption>
        <thead>
          <tr className="border-b">
            <th className="px-2 py-1.5 text-left text-xs font-medium text-muted-foreground">{t("Aşama")}</th>
            <th className={th}>{t("Ortalama")}</th>
            <th className={th}>
              <span className="inline-flex items-center gap-0.5">
                p50 <PercentileTip which="p50" />
              </span>
            </th>
            <th className={th}>
              <span className="inline-flex items-center gap-0.5">
                p95 <PercentileTip which="p95" />
              </span>
            </th>
            <th className={th}>{t("Görüşme başına toplam")}</th>
          </tr>
        </thead>
        <tbody>
          {STAGE_KEYS.map((k) => (
            <tr key={k} className="border-b border-dashed">
              <th scope="row" className="px-2 py-1.5 text-left font-normal">
                <span className="inline-flex items-center gap-2">
                  <span aria-hidden className="size-2.5 rounded-sm" style={{ background: STAGE_COLOR[k] }} />
                  {names[k].name} <span className="text-xs text-muted-foreground">{names[k].tag}</span>
                </span>
              </th>
              <td className={td}>{sec(avg[k])}</td>
              <td className={td}>{sec(stats.latency_pct[k]?.p50_ms)}</td>
              <td className={td}>{sec(stats.latency_pct[k]?.p95_ms)}</td>
              <td className={td}>{k === "tts" ? NONE : sec(totals[k])}</td>
            </tr>
          ))}
          <tr className="border-b border-dashed">
            <th scope="row" className="px-2 py-1.5 text-left font-normal">
              {t("Seslendirmenin tamamı")}
              <span className="block text-xs text-muted-foreground">{t("beklemeye girmez")}</span>
            </th>
            <td className={td}>{NONE}</td>
            <td className={td}>{NONE}</td>
            <td className={td}>{NONE}</td>
            <td className={td}>{sec(totals.tts)}</td>
          </tr>
          <tr className="font-semibold">
            <th scope="row" className="px-2 py-1.5 text-left">
              {t("Toplam bekleme")}
              <span className="block text-xs font-normal text-muted-foreground">
                {t("kullanıcı susunca ilk sese kadar")}
              </span>
            </th>
            <td className={td}>{sec(stats.avg_latency_ms)}</td>
            <td className={td}>{sec(stats.latency_pct.total?.p50_ms)}</td>
            <td className={td}>{sec(stats.latency_pct.total?.p95_ms)}</td>
            <td className={td}>{NONE}</td>
          </tr>
        </tbody>
      </table>
      <p className="mt-2 text-xs text-muted-foreground">
        {t(
          "Görüşme başına toplam: o aşamanın bir görüşme boyunca harcadığı sürenin ortalaması (yeni görüşmelerde ölçülür); seslendirmenin tamamı beklemeye girmez."
        )}
      </p>
    </div>
  )
}

/** Görüşme detayı: konuşma (soru-cevap, kim ne kadar konuştu, araya girme) ve hız (bekleme, aşamalar). */
export function CallMetrics({ call }: { call: VoiceCallDetail }) {
  const { t } = useTranslation()
  const names = useStageNames()
  const user = call.user_talk_s ?? 0
  const bot = call.bot_talk_s ?? 0
  const talked = call.user_talk_s != null && call.bot_talk_s != null && call.duration_s > 0
  const share = (v: number) => `${Math.max(0, Math.min(100, (v / call.duration_s) * 100))}%`
  // Kırılım varsa çubuk kullanıcının beklediği süreden (Pipecat parçaları); yoksa (eski görüşme) servis sürelerinden
  const parts = call.latency_parts ?? {}
  const partBars = PARTS.filter((p) => (parts[p.key] ?? 0) > 0).map((p) => ({
    key: p.key,
    value: parts[p.key],
    color: p.color,
  }))
  const bars = partBars.length
    ? partBars
    : STAGE_KEYS.map((k) => ({ key: k, value: call[k].avg_ms ?? 0, color: STAGE_COLOR[k] }))
  const barSum = bars.reduce((a, b) => a + b.value, 0)
  const slow = (call.latency_avg_ms ?? 0) > LATENCY_TARGET_MS
  const th = "px-1.5 py-1 text-right text-xs font-medium text-muted-foreground"
  const td = "px-1.5 py-1 text-right tabular-nums"
  return (
    <div className="flex flex-col gap-5">
      <section aria-labelledby="cm-talk" className="flex flex-col gap-2.5">
        <h3 id="cm-talk" className="text-xs font-medium tracking-wide text-muted-foreground uppercase">
          {t("Konuşma")}
        </h3>
        <div className="flex flex-wrap gap-x-6 gap-y-1 text-label">
          <span>
            <b className="font-semibold tabular-nums">{formatNumber(call.turns)}</b> {t("soru-cevap")}
          </span>
          <span>
            <b className="font-semibold tabular-nums">{formatNumber(call.interruptions)}</b> {t("araya girme")}
          </span>
        </div>
        {talked && (
          <>
            <div
              className="flex h-2.5 overflow-hidden rounded-full bg-muted"
              role="img"
              aria-label={t("Kullanıcı {{u}}, asistan {{b}} konuştu; gerisi sessizlik", {
                u: formatSeconds(user, t),
                b: formatSeconds(bot, t),
              })}
            >
              <span className="h-full bg-chart-2" style={{ width: share(user) }} />
              <span className="h-full bg-voice" style={{ width: share(bot) }} />
            </div>
            <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted-foreground">
              <span className="inline-flex items-center gap-1.5">
                <span aria-hidden className="size-2 rounded-sm bg-chart-2" />
                {t("Kullanıcı")} {formatSeconds(user, t)}
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span aria-hidden className="size-2 rounded-sm bg-voice" />
                {t("Asistan")} {formatSeconds(bot, t)}
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span aria-hidden className="size-2 rounded-sm bg-muted-foreground/30" />
                {t("Sessizlik")} {formatSeconds(Math.max(0, call.duration_s - user - bot), t)}
              </span>
            </div>
          </>
        )}
      </section>

      <section aria-labelledby="cm-speed" className="flex flex-col gap-2.5">
        <h3 id="cm-speed" className="text-xs font-medium tracking-wide text-muted-foreground uppercase">
          {t("Hız: kullanıcı susunca ilk sese kadar")}
        </h3>
        <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
          <span className={cn("text-2xl font-semibold tabular-nums", slow && "text-warning")}>
            {sec(call.latency_avg_ms)}
          </span>
          <span className="text-label text-muted-foreground">
            {t("ortalama bekleme · hedef 2,5 sn")}
            {call.latency_p95_ms != null && <> · {t("en yavaş %5: {{v}}", { v: sec(call.latency_p95_ms) })}</>}
          </span>
        </div>
        {barSum > 0 && (
          <div
            className="flex h-3 gap-0.5 overflow-hidden rounded-full"
            role="img"
            aria-label={partBars.length ? t("Bekleme süresinin aşamalara dağılımı") : t("Servis sürelerinin dağılımı")}
          >
            {bars.map((b) => (
              <span
                key={b.key}
                className="h-full"
                style={{ width: `${(b.value / barSum) * 100}%`, background: b.color }}
              />
            ))}
          </div>
        )}
        <table className="w-full text-label">
          <caption className="mt-1 mb-1 caption-top text-left text-label font-medium">{t("Servis süreleri")}</caption>
          <thead>
            <tr className="border-b">
              <th className="px-1.5 py-1 text-left text-xs font-medium text-muted-foreground">{t("Aşama")}</th>
              <th className={th}>{t("Ortalama")}</th>
              <th className={th}>{t("En uzun")}</th>
              <th className={th}>{t("Bu görüşmede toplam")}</th>
            </tr>
          </thead>
          <tbody>
            {STAGE_KEYS.map((k) => (
              <tr key={k} className="border-b border-dashed">
                <th scope="row" className="px-1.5 py-1 text-left font-normal">
                  <span className="inline-flex items-center gap-2">
                    <span aria-hidden className="size-2.5 rounded-sm" style={{ background: STAGE_COLOR[k] }} />
                    {names[k].name} <span className="text-xs text-muted-foreground">{names[k].tag}</span>
                  </span>
                </th>
                <td className={td}>{ms(call[k].avg_ms)}</td>
                <td className={td}>{ms(call[k].max_ms)}</td>
                <td className={td}>{k === "tts" ? NONE : sec(call[k].total_ms)}</td>
              </tr>
            ))}
            <tr className="border-b border-dashed">
              <th scope="row" className="px-1.5 py-1 text-left font-normal">
                {t("Seslendirmenin tamamı")}{" "}
                <span className="text-xs text-muted-foreground">{t("beklemeye girmez")}</span>
              </th>
              <td className={td}>{NONE}</td>
              <td className={td}>{NONE}</td>
              <td className={td}>{sec(call.tts.total_ms)}</td>
            </tr>
            <tr className="font-semibold">
              <th scope="row" className="px-1.5 py-1 text-left">
                {t("Bekleme")}{" "}
                <span className="text-xs font-normal text-muted-foreground">
                  {t("kullanıcı susunca ilk sese kadar")}
                </span>
              </th>
              <td className={td}>{ms(call.latency_avg_ms)}</td>
              <td className={td}>{NONE}</td>
              <td className={td}>{NONE}</td>
            </tr>
          </tbody>
        </table>
        <p className="text-xs text-muted-foreground">
          {t(
            "Servis süresi isteğin kendisi; aşağıdaki kırılım kullanıcının beklediği süreyi aşama aşama, geçişler dahil gösterir."
          )}
        </p>
        {call.latency_parts && <LatencyParts parts={call.latency_parts} wait={call.latency_avg_ms} />}
        {STAGE_KEYS.every((k) => call[k].total_ms == null) && (
          <p className="text-xs text-muted-foreground">
            {t("Bu görüşmede toplamlar ölçülmemiş (önceki sürüm); ortalama ve en uzun değerler görünür.")}
          </p>
        )}
      </section>
    </div>
  )
}

const PARTS = [
  { key: "endpointing_wait", color: "var(--muted-foreground)" },
  { key: "transcription", color: "var(--chart-2)" },
  { key: "turn_detection", color: "var(--chart-4)" },
  { key: "llm_inference", color: "var(--chart-1)" },
  { key: "sentence_aggregation", color: "var(--chart-3)" },
  { key: "speech_synthesis", color: "var(--voice)" },
  { key: "output_transport", color: "var(--chart-5)" },
  { key: "pipeline", color: "color-mix(in oklab, var(--muted-foreground) 35%, transparent)" },
] as const

function usePartNames(): Record<(typeof PARTS)[number]["key"], { name: string; hint: string }> {
  const { t } = useTranslation()
  return {
    endpointing_wait: { name: t("Susmayı bekleme"), hint: t("sözün bittiğine karar vermek için beklenen sessizlik") },
    transcription: { name: t("Sesi yazıya dökme"), hint: "STT" },
    turn_detection: { name: t("Söz sırası kararı"), hint: t("yazıdan sonra sorunun asistana gidişi") },
    llm_inference: { name: t("Cevabın ilk parçası"), hint: "LLM" },
    sentence_aggregation: { name: t("İlk cümleyi bekleme"), hint: t("seslendirme için cümlenin bitmesi") },
    speech_synthesis: { name: t("İlk ses"), hint: "TTS" },
    output_transport: { name: t("Sesin iletimi"), hint: t("tarayıcıya gidiş ve çalmaya başlama") },
    pipeline: { name: t("Diğer"), hint: t("geçişler ve adı konmamış süre") },
  }
}

/** Bekleme kırılımı (Pipecat): kullanıcı susunca ilk sese kadar geçen süre parça parça, cevap başına ortalama. */
function LatencyParts({ parts, wait }: { parts: Record<string, number>; wait?: number | null }) {
  const { t } = useTranslation()
  const names = usePartNames()
  const rows = PARTS.filter((p) => (parts[p.key] ?? 0) > 0).map((p) => ({ ...p, value: parts[p.key] }))
  const total = rows.reduce((a, r) => a + r.value, 0)
  if (total <= 0) return null
  const pct = (v: number) => formatPercent(v / total)
  const top = rows.reduce((a, r) => (r.value > a.value ? r : a))
  return (
    <section aria-labelledby="cm-parts" className="mt-2 flex flex-col gap-2.5">
      <h4 id="cm-parts" className="text-label font-medium">
        {t("Bekleme nereye gidiyor")}
      </h4>
      <p className="text-xs text-muted-foreground">
        {t("Kullanıcının beklediği süre, cevap başına ortalama; toplamı {{total}}. En büyük pay: {{name}} ({{pct}}).", {
          // Toplam üst rakamla aynı aralık (yeni kayıtta parçalar beklemenin kendisi; ayrı yuvarlama farkı görünmesin)
          total: sec(wait ?? total),
          name: names[top.key].name,
          pct: pct(top.value),
        })}
      </p>
      <div className="flex h-3 gap-0.5 overflow-hidden rounded-full" role="img" aria-label={t("Bekleme kırılımı")}>
        {rows.map((r) => (
          <span key={r.key} className="h-full" style={{ width: `${(r.value / total) * 100}%`, background: r.color }} />
        ))}
      </div>
      <table className="w-full text-label">
        <caption className="sr-only">{t("Bekleme kırılımı")}</caption>
        <tbody>
          {rows.map((r) => (
            <tr key={r.key} className="border-b border-dashed last:border-0">
              <th scope="row" className="px-1.5 py-1 text-left font-normal">
                <span className="inline-flex items-center gap-2">
                  <span aria-hidden className="size-2.5 shrink-0 rounded-sm" style={{ background: r.color }} />
                  {names[r.key].name}
                  <span className="text-xs text-muted-foreground">{names[r.key].hint}</span>
                </span>
              </th>
              <td className="px-1.5 py-1 text-right tabular-nums">{ms(r.value)}</td>
              <td className="w-12 px-1.5 py-1 text-right text-muted-foreground tabular-nums">{pct(r.value)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  )
}
