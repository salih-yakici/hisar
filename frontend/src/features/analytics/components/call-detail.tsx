/** Sesli görüşmenin ayrıntısı (SES S6b): transkript (Sanal temsilci / Kullanıcı, an, kesilen cümle), analiz (özet,
 * neden, konular, ton), kalite kontrol listesi (sonuç, kanıt cümlesi; transkriptte tura gider), konuşma ölçüleri ve
 * hatalar. Veri çekmez. */
import type { ReactNode } from "react"
import { BotIcon, LoaderCircleIcon, UserIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { cn } from "cn"

import { StatusBadge, type StatusTone } from "@/components/shared/status-badge"
import { checkOutResultAnyOf0Values } from "@/lib/api-types.gen"
import { enumMap } from "@/lib/enum-map"
import { messageForCode } from "@/lib/errors"
import { formatDateTime } from "@/lib/format"
import {
  ANALYSIS,
  CHECK_RESULTS,
  END_REASONS,
  SENTIMENTS,
  STAGES,
  clock,
  formatSeconds,
  percent,
  stageOf,
} from "../calls"
import type { VoiceCallDetail } from "../types"
import { CallMetrics } from "./call-metrics"

const RESULT_TONE = enumMap(checkOutResultAnyOf0Values)<StatusTone>({
  uydu: "success",
  uymadi: "danger",
  gecersiz: "neutral",
  met: "success",
  not_met: "danger",
  not_applicable: "neutral",
})
const MOOD_TONE = {
  olumlu: "success",
  notr: "neutral",
  olumsuz: "danger",
  positive: "success",
  neutral: "neutral",
  negative: "danger",
} as const

function Card({ title, children, id }: { title: string; children: ReactNode; id: string }) {
  return (
    <section aria-labelledby={id} className="flex min-w-0 flex-col gap-3 rounded-xl border bg-card p-5 shadow-xs">
      <h2 id={id} className="text-base font-semibold">
        {title}
      </h2>
      {children}
    </section>
  )
}

function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex items-baseline justify-between gap-3 text-label">
      <dt className="text-muted-foreground">{label}</dt>
      <dd className="text-right font-medium tabular-nums">{children}</dd>
    </div>
  )
}

export function CallDetail({
  call,
  assistantName,
  compact = false,
}: {
  call: VoiceCallDetail
  assistantName: string
  /** Dar alanda (liste yanındaki panel) bölümler alt alta */
  compact?: boolean
}) {
  const { t } = useTranslation()
  const cited = new Set(call.checklist.map((c) => c.turn).filter((n): n is number => n != null))
  const toTurn = (n: number) => document.getElementById(`turn-${n}`)?.scrollIntoView({ block: "center" })
  return (
    <div className="flex flex-col gap-4">
      <dl className="flex flex-wrap gap-x-6 gap-y-1 text-label">
        {[
          [t("Asistan"), assistantName],
          [t("Kişi"), call.actor],
          [t("Başlangıç"), formatDateTime(call.created_at)],
          [t("Süre"), formatSeconds(call.duration_s, t)],
          [t("Bitiş nedeni"), t(END_REASONS[call.end_reason] ?? call.end_reason)],
        ].map(([k, v]) => (
          <div key={k} className="flex gap-1.5">
            <dt className="text-muted-foreground">{k}:</dt>
            <dd className="font-medium">{v}</dd>
          </div>
        ))}
      </dl>

      <div className={cn("grid gap-4", !compact && "lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]")}>
        <Card title={t("Transkript")} id="call-transcript">
          {call.purged ? (
            <p className="text-label text-muted-foreground">
              {t("Saklama süresi dolduğu için görüşmenin yazısı ve analiz metni silindi; ölçüler kaldı.")}
            </p>
          ) : call.transcript.length === 0 ? (
            <p className="text-label text-muted-foreground">{t("Bu görüşmede konuşma yazıya dökülmedi.")}</p>
          ) : (
            <ol className="flex flex-col gap-3" aria-label={t("Görüşmenin yazısı")}>
              {call.transcript.map((turn) => {
                const user = turn.role === "user"
                return (
                  <li
                    key={turn.seq}
                    id={`turn-${turn.seq}`}
                    className={cn(
                      "flex max-w-[88%] scroll-mt-24 gap-2",
                      user ? "flex-row-reverse self-end" : "self-start"
                    )}
                  >
                    <span
                      aria-hidden
                      className={cn(
                        "mt-5 flex size-7 shrink-0 items-center justify-center rounded-full",
                        user ? "bg-primary/10 text-primary" : "bg-voice/10 text-voice"
                      )}
                    >
                      {user ? <UserIcon className="size-3.5" /> : <BotIcon className="size-3.5" />}
                    </span>
                    <div className={cn("flex min-w-0 flex-col gap-1", user && "items-end")}>
                      <span className="text-xs text-muted-foreground">
                        {user ? t("Kullanıcı") : t("Sanal temsilci")} ·{" "}
                        <span className="tabular-nums">{clock(turn.at_ms)}</span>
                        {turn.interrupted && <> · {t("sözü kesildi")}</>}
                      </span>
                      <p
                        className={cn(
                          "rounded-lg px-3 py-2 text-sm break-words",
                          user ? "bg-primary text-primary-foreground" : "bg-muted",
                          cited.has(turn.seq) && "ring-2 ring-warning/60"
                        )}
                      >
                        {turn.text}
                      </p>
                    </div>
                  </li>
                )
              })}
            </ol>
          )}
        </Card>

        <div className="flex min-w-0 flex-col gap-4">
          <Card title={t("Analiz")} id="call-analysis">
            {call.analysis_status === "done" ? (
              <>
                {call.summary && <p className="text-sm">{call.summary}</p>}
                <dl className="flex flex-col gap-2">
                  {call.reason && <Row label={t("Arama nedeni")}>{call.reason}</Row>}
                  {call.sentiment && (
                    <Row label={t("Kullanıcının tonu")}>
                      <StatusBadge tone={MOOD_TONE[call.sentiment as keyof typeof MOOD_TONE] ?? "neutral"}>
                        {t(SENTIMENTS[call.sentiment] ?? call.sentiment)}
                      </StatusBadge>
                    </Row>
                  )}
                  {call.quality_score != null && <Row label={t("Kalite puanı")}>{percent(call.quality_score)}</Row>}
                </dl>
                {call.topics.length > 0 && (
                  <ul className="flex flex-wrap gap-1.5" aria-label={t("Konular")}>
                    {call.topics.map((x) => (
                      <li key={x}>
                        <StatusBadge tone="neutral">{x}</StatusBadge>
                      </li>
                    ))}
                  </ul>
                )}
              </>
            ) : (
              <p className="flex items-center gap-2 text-label text-muted-foreground" aria-live="polite">
                {call.analysis_status === "pending" && (
                  <LoaderCircleIcon aria-hidden className="size-4 motion-safe:animate-spin" />
                )}
                {t(ANALYSIS[call.analysis_status] ?? call.analysis_status)}
                {call.analysis_status === "failed" &&
                  call.analysis_error &&
                  ` · ${messageForCode(call.analysis_error)}`}
              </p>
            )}
          </Card>

          {call.checklist.length > 0 && (
            <Card title={t("Kalite kontrol listesi")} id="call-checks">
              <ul className="flex flex-col gap-3">
                {call.checklist.map((c) => (
                  <li key={c.item} className="flex flex-col gap-1">
                    <div className="flex items-start justify-between gap-3">
                      <span className="min-w-0 text-sm break-words">{c.item}</span>
                      {c.result ? (
                        <StatusBadge tone={RESULT_TONE[c.result]}>{t(CHECK_RESULTS[c.result])}</StatusBadge>
                      ) : (
                        <StatusBadge tone="neutral">{t("Değerlendirilmedi")}</StatusBadge>
                      )}
                    </div>
                    {c.evidence && (
                      <blockquote className="border-l-2 pl-2 text-label break-words text-muted-foreground">
                        “{c.evidence}”
                        {c.turn != null && !call.purged && (
                          <button
                            type="button"
                            className="ml-1 text-primary underline-offset-2 hover:underline focus-visible:underline"
                            onClick={() => toTurn(c.turn as number)}
                          >
                            {t("transkriptte gör")}
                          </button>
                        )}
                      </blockquote>
                    )}
                  </li>
                ))}
              </ul>
            </Card>
          )}

          <Card title={t("Konuşma ölçüleri")} id="call-metrics">
            <CallMetrics call={call} />
            {call.errors.length > 0 && (
              <div className="flex flex-col gap-1.5 border-t pt-3">
                <span className="text-label text-muted-foreground">
                  {t("Hatalar ({{count}})", { count: call.errors.length })}
                </span>
                <ul className="flex flex-wrap gap-1.5">
                  {call.errors.map((e, i) => (
                    <li key={`${e}-${i}`}>
                      <StatusBadge tone="danger">
                        {t(STAGES[stageOf(e)])}: {e.includes(":") ? e.split(":").slice(1).join(":") : e}
                      </StatusBadge>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </Card>
        </div>
      </div>
    </div>
  )
}
