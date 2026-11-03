/** Süren ya da durdurulan cevap: canlı metin, son adımın adı; durdurulunca not ve yarım metin kalır. */
import { SquareIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import type { ChatStepRef } from "@/lib/chat/types"
import { StreamingAnswer } from "./answer"
import { PlanCard, latestPlan, stepLabel } from "./steps"
import type { ChatSpeaker } from "./conversation-types"

export function LiveAnswer({
  live,
  stopped,
  showPlan,
  speaker,
  pendingLabel,
}: {
  live: { text: string; steps: ChatStepRef[] }
  stopped: boolean
  showPlan: boolean
  speaker?: ChatSpeaker
  pendingLabel: string
}) {
  const { t } = useTranslation()
  const plan = showPlan ? latestPlan(live.steps) : null
  return (
    <li className="flex flex-col gap-2">
      {plan && plan.length > 0 && <PlanCard items={plan} live={!stopped} />}
      {live.text ? (
        <StreamingAnswer text={live.text} speaker={speaker} />
      ) : (
        !stopped && (
          <div role="status" aria-live="polite" className="flex flex-col gap-2">
            <span className="text-[13px] text-muted-foreground">
              {live.steps.length ? stepLabel(live.steps[live.steps.length - 1]) + "…" : pendingLabel}
            </span>
            <Skeleton className="h-4 w-3/4 rounded-sm" />
            <Skeleton className="h-4 w-1/2 rounded-sm" />
          </div>
        )
      )}
      {stopped && (
        <p role="status" className="rounded-md border bg-muted/40 px-3 py-2 text-[13px] text-muted-foreground">
          {t("Durdurdun. Sorun yazı kutusunda; düzeltip yeniden gönderebilirsin. Bu tur konuşmaya kaydedilmedi.")}
        </p>
      )}
    </li>
  )
}

/** Koşu sürerken Gönder'in yerinde; Esc de durdurur. */
export function StopButton({ onStop }: { onStop: () => void }) {
  const { t } = useTranslation()
  return (
    <Button
      type="button"
      variant="outline"
      className="border-destructive/40 text-destructive hover:bg-destructive/10 hover:text-destructive"
      onClick={onStop}
      title={t("Durdur (Esc)")}
    >
      <SquareIcon aria-hidden className="fill-current" />
      {t("Durdur")}
    </Button>
  )
}
