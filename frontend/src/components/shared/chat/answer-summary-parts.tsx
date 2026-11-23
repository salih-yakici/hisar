/** Özet kartları ve tablo rozetleri (skill: result-summary): içerik asistandan ya da betikten, arayüz yalnızca çizer. */
import type { ReactNode } from "react"
import { useTranslation } from "react-i18next"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { parseNextSteps, parseSummary } from "@/lib/answer-format"
import type { SummaryCard } from "@/lib/answer-format"
import type { StatusTone } from "@/components/shared/status-badge"
import type { ChatReply } from "@/lib/chat/types"
import { cn } from "cn"

const CARD: Record<StatusTone, string> = {
  danger: "border-destructive/30 bg-destructive/10 text-destructive",
  warning: "border-warning/30 bg-warning/10 text-warning",
  success: "border-success/30 bg-success/10 text-success",
  neutral: "border-border bg-secondary text-foreground",
}
const normal = (text: string) => text.trim().toLocaleLowerCase("tr")

/** Betik çıktısındaki blok önce gelir (sayıyı model yazmadı); yoksa cevaptaki. */
export function replySummary(reply: ChatReply): { cards: SummaryCard[]; counted: boolean } | null {
  for (let i = reply.steps.length - 1; i >= 0; i--) {
    const step = reply.steps[i]
    const cards = step.tool === "run_code" ? parseSummary(step.output) : null
    if (cards) return { cards, counted: true }
  }
  const cards = parseSummary(reply.answer)
  return cards && { cards, counted: false }
}

export function SummaryCards({ cards, counted }: { cards: SummaryCard[]; counted: boolean }) {
  const { t } = useTranslation()
  return (
    <section aria-label={t("Özet")} className="flex flex-col gap-1.5">
      <dl className="grid grid-cols-[repeat(auto-fit,minmax(7rem,1fr))] gap-2">
        {cards.map((c) => (
          <div key={c.label} className={cn("flex flex-col-reverse gap-0.5 rounded-lg border px-3 py-2", CARD[c.tone])}>
            <dt className="text-xs">{c.label}</dt>
            <dd className="text-2xl font-semibold tabular-nums">{c.value}</dd>
          </div>
        ))}
      </dl>
      {counted && <p className="text-xs text-muted-foreground">{t("Sayıları betik saydı, model yazmadı.")}</p>}
    </section>
  )
}

/** Hücre metni bir kartın adıyla aynıysa rozet: renk içerikten değil, özet bloğundan gelir. */
export function CellBadge({ text, cards, fallback }: { text: string; cards: SummaryCard[]; fallback: ReactNode }) {
  const card = cards.find((c) => normal(c.label) === normal(text))
  if (!card) return fallback
  return <StatusBadge tone={card.tone}>{text}</StatusBadge>
}

/** Sonraki adım düğmeleri: yalnızca soru gönderir; yazma işlemi yine onay kartından geçer. */
export function NextSteps({
  reply,
  disabled,
  onPick,
}: {
  reply: ChatReply | null
  disabled: boolean
  onPick: (text: string) => void
}) {
  const { t } = useTranslation()
  const steps = reply && !reply.pending_action ? parseNextSteps(reply.answer) : []
  if (steps.length === 0) return null
  return (
    <div role="group" aria-label={t("Sonraki adımlar")} className="flex flex-wrap gap-2">
      {steps.map((step) => (
        <Button
          key={step}
          type="button"
          variant="outline"
          size="sm"
          className="h-auto max-w-full py-1.5 text-left whitespace-normal"
          disabled={disabled}
          onClick={() => onPick(step)}
        >
          {step}
        </Button>
      ))}
    </div>
  )
}
