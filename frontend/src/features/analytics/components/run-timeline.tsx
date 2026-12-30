import {
  BotIcon,
  OctagonMinusIcon,
  RotateCcwIcon,
  SearchCheckIcon,
  ShieldCheckIcon,
  ShuffleIcon,
  WrenchIcon,
  type LucideIcon,
} from "lucide-react"
import { cn } from "cn"
import type { TFunction } from "i18next"
import { useTranslation } from "react-i18next"

import { StatusBadge } from "@/components/shared/status-badge"
import { runEventOutKValues } from "@/lib/api-types.gen"
import { enumMap } from "@/lib/enum-map"
import { formatDateTime, numberFormat } from "@/lib/format"
import { CHANNELS, FINISHES, PROBLEMS, TOOL_ERRORS, finishOf } from "../runs"
import type { RunDetail, RunEvent } from "../types"
import { lookup } from "@/lib/lookup"

const seconds = (ms: number) => numberFormat({ maximumFractionDigits: 1 }).format(ms / 1000)

/** Ön kontrol karar veremediyse (zaman aşımı, hata, okunamayan cevap) arama yapılmıştır. */
const undecided = (e: RunEvent) => e.k === "route" && e.reason != null && e.reason !== "model"
const reasonOf = (e: RunEvent, t: TFunction) => t(PROBLEMS[e.reason ?? ""] ?? e.reason ?? "")

/**
 * Olay türü başına ikon, etiket ve ayrıntı (S18): değer kümesi üretilen `runEventOutKValues`'tan; yeni tür eksik satır
 * olarak derleme hatası verir, başka bir türün etiketine sessizce düşmez (AKK).
 */
const EVENTS = enumMap(runEventOutKValues)<{
  Icon: LucideIcon
  describe: (e: RunEvent, t: TFunction) => [string, string]
  /** Olayın kendisi uyarıdır */
  warn?: true
}>({
  model: {
    Icon: BotIcon,
    describe: (e, t) => [
      e.fallback ? t("Model turu (yedek model)") : t("Model turu"),
      e.problem
        ? t(PROBLEMS[e.problem] ?? e.problem)
        : e.tools
          ? t("{{count}} araç istedi", { count: e.tools })
          : t("cevap yazdı"),
    ],
  },
  tool: {
    Icon: WrenchIcon,
    describe: (e, t) => [
      e.tool ?? t("Araç"),
      e.pending
        ? t("onay bekliyor")
        : e.ok
          ? e.count != null
            ? t("{{count}} kayıt", { count: e.count })
            : t("başarılı")
          : t(TOOL_ERRORS[e.error ?? "failed"] ?? e.error ?? ""),
    ],
  },
  retry: { Icon: RotateCcwIcon, describe: (e, t) => [t("Yeniden istendi"), reasonOf(e, t)] },
  fallback: { Icon: ShuffleIcon, describe: (e, t) => [t("Yedek modele geçildi"), reasonOf(e, t)] },
  route: {
    Icon: SearchCheckIcon,
    describe: (e, t) => [
      e.phase === "guard" ? t("Kaynak koruması ön kontrolü") : t("Arama ön kontrolü"),
      undecided(e) ? t("karar verilemedi, arandı") : e.search ? t("doküman gerekli") : t("doküman gerekmez"),
    ],
  },
  // KAY: iki tür arka uçtan sonra gelir; o zamana kadar haritaya girmez (enumMap)
  approval: { Icon: ShieldCheckIcon, describe: (e, t) => [t("Yazma onayı"), e.tool ?? ""] },
  limit: {
    Icon: OctagonMinusIcon,
    warn: true,
    describe: (e, t) => [
      t("Araç sınırına takıldı"),
      [e.tool, e.count != null && t("{{count}} çağrı yapılmadı", { count: e.count })].filter(Boolean).join(" · "),
    ],
  },
})

/**
 * Tek koşunun zaman çizelgesi (ADR-050): model turları, araç adımları, yeniden deneme, yedek model ve arama ön kontrolü
 * olayları.
 * Soru, cevap, araç girdisi / çıktısı yok (ANAYASA §7.7) — yalnızca ad, süre, sonuç, sayı. Veri çekmez.
 */
export function RunTimeline({ run }: { run: RunDetail }) {
  const { t } = useTranslation()
  const finish = lookup(FINISHES, finishOf(run)) ?? FINISHES.error
  const longest = Math.max(1, ...run.timeline.map((e) => e.ms ?? 0))
  const facts: [string, string][] = [
    [t("Süre"), t("{{n}} sn", { n: seconds(run.duration_ms) })],
    [t("Model turu"), String(run.turns)],
    [t("Araç adımı"), String(run.tool_calls.length)],
    [
      t("Token (girdi / çıktı)"),
      `${numberFormat().format(run.prompt_tokens)} / ${numberFormat().format(run.completion_tokens)}`,
    ],
    [t("Yeniden deneme"), String(run.retries)],
    [t("Yedek model"), run.fallback_used ? t("Denendi") : t("Hayır")],
  ]
  return (
    <div className="flex flex-col gap-5">
      <section className="flex flex-col gap-4 rounded-xl border bg-card p-5 shadow-xs">
        <div className="flex flex-wrap items-center gap-2">
          <h2 className="text-base font-semibold">{run.assistant_name}</h2>
          <StatusBadge tone={finish.tone}>{t(finish.label)}</StatusBadge>
          <span className="text-label text-muted-foreground">
            {t(CHANNELS[run.channel] ?? run.channel)} · {formatDateTime(run.started_at)}
          </span>
        </div>
        <dl className="grid grid-cols-2 gap-x-6 gap-y-3 sm:grid-cols-3">
          {facts.map(([label, value]) => (
            <div key={label} className="flex flex-col gap-0.5">
              <dt className="text-xs text-muted-foreground">{label}</dt>
              <dd className="font-semibold tabular-nums">{value}</dd>
            </div>
          ))}
        </dl>
        {(run.error_code || run.request_id) && (
          <p className="flex flex-wrap gap-x-4 gap-y-1 text-label text-muted-foreground">
            {run.error_code && (
              <span>
                {t("Hata kodu")}:{" "}
                <code className="font-mono" translate="no">
                  {run.error_code}
                </code>
              </span>
            )}
            {run.request_id && <span className="break-all">{t("Referans: {{id}}", { id: run.request_id })}</span>}
          </p>
        )}
      </section>

      <section aria-labelledby="time-schedule" className="flex flex-col gap-3 rounded-xl border bg-card p-5 shadow-xs">
        <div className="flex flex-col gap-1">
          <h2 id="time-schedule" className="text-base font-semibold">
            {t("Zaman çizelgesi")}
          </h2>
          <p className="text-label text-muted-foreground">
            {t("Soru, cevap ve araç girdileri burada yer almaz; yalnızca adımların adı, süresi ve sonucu.")}
          </p>
        </div>
        {run.timeline.length === 0 ? (
          <p className="text-sm text-muted-foreground">
            {t("Bu koşu için ayrıntı yok (koşu izi eklenmeden önce kaydedilmiş).")}
          </p>
        ) : (
          <ol className="flex flex-col gap-2">
            {run.timeline.map((e, i) => (
              <TimelineRow key={i} event={e} longest={longest} />
            ))}
          </ol>
        )}
      </section>
    </div>
  )
}

function TimelineRow({ event: e, longest }: { event: RunEvent; longest: number }) {
  const { t } = useTranslation()
  const failed = e.k === "tool" && e.ok === false
  const { Icon, describe, warn: warns } = EVENTS[e.k]
  const warn = warns || e.k === "retry" || e.k === "fallback" || undecided(e) || !!e.problem
  const [label, detail] = describe(e, t)
  return (
    <li className="flex flex-col gap-1.5 rounded-lg border p-3 sm:flex-row sm:items-center sm:gap-4">
      <span className="flex min-w-0 flex-1 items-start gap-2">
        <Icon
          aria-hidden
          className={cn(
            "mt-0.5 size-4 shrink-0",
            failed ? "text-destructive" : warn ? "text-warning" : "text-muted-foreground"
          )}
        />
        <span className="flex min-w-0 flex-col">
          <span
            className={cn("text-sm font-medium break-all", e.k === "tool" && "font-mono")}
            translate={e.k === "tool" ? "no" : undefined}
          >
            {label}
          </span>
          {detail && (
            <span className={cn("text-xs", failed ? "text-destructive" : "text-muted-foreground")}>{detail}</span>
          )}
        </span>
      </span>
      {e.ms != null && (
        <span className="flex items-center gap-2 sm:w-56">
          <span className="h-1.5 flex-1 overflow-hidden rounded-full bg-secondary" aria-hidden>
            <span
              className={cn("block h-full rounded-full", failed ? "bg-destructive" : "bg-primary")}
              style={{ width: `${Math.max(2, Math.round((100 * e.ms) / longest))}%` }}
            />
          </span>
          <span className="w-16 text-right text-xs text-muted-foreground tabular-nums">
            {t("{{n}} sn", { n: seconds(e.ms) })}
          </span>
        </span>
      )}
      {e.k === "model" && e.tokens ? (
        <span className="text-xs text-muted-foreground tabular-nums sm:w-20 sm:text-right">
          {t("{{n}} token", { n: numberFormat().format(e.tokens) })}
        </span>
      ) : null}
    </li>
  )
}
