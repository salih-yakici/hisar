/** Çalışma paneli (Playground): ajanın planı, canlı adımları, kaynakları ve dosyaları sohbetin yanında. */
import { useEffect, useRef, useState } from "react"
import { useTranslation } from "react-i18next"
import { GeneratedFiles, sourceLabel } from "@/components/shared/chat/answer-parts"
import type { ChatActivity } from "@/components/shared/chat/conversation-types"
import { PLAN_TOOL, PlanCard, latestPlan } from "@/components/shared/chat/plan-card"
import { StepItems } from "@/components/shared/chat/step-parts"
import { RunDetails } from "@/components/shared/playground/run-details"
import { clock } from "@/components/shared/playground/run-details-model"
import { StatusBadge } from "@/components/shared/status-badge"
import { citedNumbers } from "@/lib/answer-format"
import { SECOND_MS } from "@/lib/query-timing"

function useElapsed(running: boolean): number {
  const [seconds, setSeconds] = useState(0)
  useEffect(() => {
    if (!running) return
    const started = Date.now()
    const tick = () => setSeconds(Math.floor((Date.now() - started) / 1000))
    tick()
    const timer = setInterval(tick, SECOND_MS)
    return () => clearInterval(timer)
  }, [running])
  return seconds
}

function Status({ activity, seconds }: { activity: ChatActivity; seconds: number }) {
  const { t } = useTranslation()
  if (activity.pending && activity.queued)
    return (
      <StatusBadge tone="neutral">
        {t("Sırada · {{position}}. sıra", { position: activity.queued.position })}
      </StatusBadge>
    )
  if (activity.pending)
    return <StatusBadge tone="warning">{t("Çalışıyor · {{time}}", { time: clock(seconds) })}</StatusBadge>
  if (activity.failed) return <StatusBadge tone="danger">{t("Hata")}</StatusBadge>
  if (activity.stopped) return <StatusBadge tone="neutral">{t("Durduruldu")}</StatusBadge>
  if (activity.reply?.pending_action) return <StatusBadge tone="warning">{t("Onayını bekliyor")}</StatusBadge>
  if (activity.reply) return <StatusBadge tone="success">{t("Tamamlandı")}</StatusBadge>
  return <StatusBadge tone="neutral">{t("Hazır")}</StatusBadge>
}

export function WorkPanel({ activity }: { activity: ChatActivity }) {
  const { t } = useTranslation()
  // Asistan sırasında koşu başlamamıştır, süre sıra bitince başlar; kod sırası (CAK) koşunun içindedir
  const notStarted = !!activity.queued && !activity.queued.code
  const seconds = useElapsed(activity.pending && !notStarted)
  const stepsEnd = useRef<HTMLDivElement>(null)
  const plan = latestPlan(activity.steps)
  const steps = activity.steps.filter((s) => s.tool !== PLAN_TOOL)
  const reply = activity.reply
  const cited = reply ? citedNumbers(reply.answer) : new Set<number>()
  const sources = reply?.sources.filter((s) => cited.has(s.n)) ?? []
  const files = reply?.files ?? []
  const documents = new Map(reply?.sources.map((s) => [s.document_id, s.filename]))
  const idle = !plan && steps.length === 0 && sources.length === 0 && files.length === 0

  useEffect(() => {
    if (activity.pending) stepsEnd.current?.scrollIntoView?.({ block: "nearest" })
  }, [activity.pending, steps.length])

  return (
    <aside
      aria-label={t("Çalışma paneli")}
      className="flex min-w-0 flex-col gap-4 rounded-xl border bg-card p-4 shadow-xs lg:sticky lg:top-20 lg:max-h-[calc(100dvh-6rem)] lg:overflow-y-auto"
    >
      <div className="flex items-center justify-between gap-2">
        <h2 className="text-card-title font-semibold">{t("Çalışma paneli")}</h2>
        <Status activity={activity} seconds={seconds} />
      </div>
      {idle ? (
        <p className="text-label text-muted-foreground">
          {activity.pending && notStarted
            ? t(
                "Kurumunda şu an çok kişi asistan kullanıyor; koşu sırada bekliyor. Sıra gelince adımlar burada görünür."
              )
            : activity.pending
              ? t("Asistan işe başladı; ilk adım birazdan burada görünür.")
              : t("Asistan çalışınca planı, attığı adımlar, kaynakları ve ürettiği dosyalar burada görünür.")}
        </p>
      ) : (
        <>
          {plan && plan.items.length > 0 && <PlanCard plan={plan} live={activity.pending} />}
          {steps.length > 0 && (
            <section aria-label={t("Adımlar")} aria-live="polite" className="flex flex-col gap-1 text-label">
              <div className="flex items-center justify-between gap-2">
                <h3 className="font-medium">{t("Adımlar ({{count}})", { count: steps.length })}</h3>
                <RunDetails activity={activity} elapsed={seconds} documents={documents} />
              </div>
              <div className="max-h-96 overflow-y-auto text-muted-foreground">
                <StepItems steps={steps} documents={documents} />
                <div ref={stepsEnd} />
              </div>
            </section>
          )}
          {sources.length > 0 && (
            <section aria-label={t("Kaynaklar")} className="flex flex-col gap-1 border-t pt-3 text-label">
              <h3 className="font-medium">{t("Kaynaklar ({{count}})", { count: sources.length })}</h3>
              <ol className="flex flex-col gap-1">
                {sources.map((s) => (
                  <li key={s.n} className="break-words">
                    <span className="text-muted-foreground tabular-nums">[{s.n}]</span> {sourceLabel(s)}
                  </li>
                ))}
              </ol>
            </section>
          )}
          {files.length > 0 && (
            <section aria-label={t("Dosyalar")} className="flex flex-col gap-2 border-t pt-3 text-label">
              <h3 className="font-medium">{t("Dosyalar")}</h3>
              <GeneratedFiles files={files} />
            </section>
          )}
        </>
      )}
    </aside>
  )
}
