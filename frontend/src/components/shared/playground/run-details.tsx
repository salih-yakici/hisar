/** Koşu ayrıntısı (Playground): her adımın girdisi, sonucu ve süresi geniş çekmecede; panel kısa kalır. */
import { useId, useState } from "react"
import {
  BookOpenIcon,
  BotIcon,
  ChevronRightIcon,
  FileTextIcon,
  GlobeIcon,
  ListChecksIcon,
  ListTreeIcon,
  PenLineIcon,
  PlugIcon,
  TerminalIcon,
  WrenchIcon,
} from "lucide-react"
import type { LucideIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { CodeBlock } from "@/components/shared/code-block"
import type { ChatActivity } from "@/components/shared/chat/conversation-types"
import { failureLabel, stepLabel } from "@/components/shared/chat/step-labels"
import type { DocumentNames } from "@/components/shared/chat/step-labels"
import {
  argumentsText,
  clock,
  durationText,
  filterSteps,
  runSummary,
  stepKind,
  stepOutcome,
} from "@/components/shared/playground/run-details-model"
import type { StepKind, StepOutcome } from "@/components/shared/playground/run-details-model"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle, SheetTrigger } from "@/components/ui/sheet"
import { withoutSummary } from "@/lib/answer-format"
import type { ChatStepRef } from "@/lib/chat/types"
import { numberFormat } from "@/lib/format"
import { k, translate } from "@/lib/i18n"

const KINDS: Record<StepKind, { icon: LucideIcon; label: string }> = {
  plan: { icon: ListChecksIcon, label: k("Plan") },
  skill: { icon: BookOpenIcon, label: k("Skill") },
  code: { icon: TerminalIcon, label: k("Kod") },
  documents: { icon: FileTextIcon, label: k("Doküman") },
  browser: { icon: GlobeIcon, label: k("Tarayıcı") },
  write: { icon: PenLineIcon, label: k("Yazma") },
  system: { icon: PlugIcon, label: k("Bağlı sistem") },
  agent: { icon: BotIcon, label: k("Alt görev") },
  other: { icon: WrenchIcon, label: k("Araç") },
}

const OUTCOMES: Record<StepOutcome, { tone: "success" | "danger" | "warning" | "neutral"; label: string }> = {
  ok: { tone: "success", label: k("Başarılı") },
  failed: { tone: "danger", label: k("Başarısız") },
  pending: { tone: "warning", label: k("Onay bekliyor") },
  empty: { tone: "neutral", label: k("Sonuç boş") },
  rejected: { tone: "neutral", label: k("Vazgeçildi") },
}

const seconds = (n: number) => translate("{{n}} sn", { n: numberFormat({ maximumFractionDigits: 1 }).format(n) })

export function RunDetails({
  activity,
  elapsed,
  documents,
}: {
  activity: ChatActivity
  elapsed: number
  documents: DocumentNames
}) {
  const { t } = useTranslation()
  const [failedOnly, setFailedOnly] = useState(false)
  const [showPlan, setShowPlan] = useState(false)
  const summary = runSummary(activity.steps, activity.reply)
  const steps = filterSteps(activity.steps, { failedOnly, showPlan })
  const nf = numberFormat()
  const duration = activity.pending
    ? clock(elapsed)
    : summary.durationMs != null
      ? durationText(summary.durationMs, seconds)
      : "—"
  return (
    <Sheet>
      <SheetTrigger asChild>
        <Button type="button" variant="outline" size="sm">
          <ListTreeIcon aria-hidden /> {t("Ayrıntılar")}
        </Button>
      </SheetTrigger>
      <SheetContent side="right" className="overflow-y-auto data-[side=right]:w-full data-[side=right]:sm:max-w-2xl">
        <SheetHeader>
          <SheetTitle>{t("Koşu ayrıntısı")}</SheetTitle>
          <SheetDescription>
            {t("Asistanın attığı her adımın girdisi, sonucu ve süresi. Sonuçlar yalnızca sana görünür, kaydedilmez.")}
          </SheetDescription>
        </SheetHeader>
        <div className="flex flex-col gap-4 px-4 pb-6">
          <dl className="grid grid-cols-2 gap-2 sm:grid-cols-4">
            <Metric label={t("Süre")} value={duration} />
            <Metric label={t("Adım")} value={nf.format(summary.steps)} />
            <Metric
              label={t("Hata")}
              value={nf.format(summary.failed)}
              tone={summary.failed > 0 ? "danger" : undefined}
            />
            <Metric
              label={t("Jeton (giden / gelen)")}
              value={
                summary.promptTokens != null
                  ? `${nf.format(summary.promptTokens)} / ${nf.format(summary.completionTokens ?? 0)}`
                  : "—"
              }
            />
          </dl>
          <div role="group" aria-label={t("Süzgeç")} className="flex flex-wrap gap-2">
            <Toggle pressed={failedOnly} onChange={setFailedOnly} label={t("Yalnız hatalar")} />
            <Toggle pressed={showPlan} onChange={setShowPlan} label={t("Plan güncellemelerini göster")} />
          </div>
          {activity.steps.length === 0 ? (
            <p className="rounded-md border border-dashed p-4 text-label text-muted-foreground">
              {activity.pending
                ? t("Asistan işe başladı; ilk adım birazdan burada görünür.")
                : t("Asistanı çalıştırınca her adımın girdisi, sonucu ve süresi burada görünür.")}
            </p>
          ) : steps.length === 0 ? (
            <p className="rounded-md border border-dashed p-4 text-label text-muted-foreground">
              {failedOnly ? t("Hatalı adım yok.") : t("Gösterilecek adım yok.")}
            </p>
          ) : (
            <ol aria-label={t("Adımlar")} aria-live="polite" className="flex flex-col gap-1.5">
              {steps.map((s, i) => (
                <StepRow key={i} step={s} n={i + 1} slowest={summary.slowest} documents={documents} />
              ))}
            </ol>
          )}
        </div>
      </SheetContent>
    </Sheet>
  )
}

function Metric({ label, value, tone }: { label: string; value: string; tone?: "danger" }) {
  return (
    <div className="flex flex-col gap-0.5 rounded-md border bg-muted/30 px-3 py-2">
      <dt className="text-xs text-muted-foreground">{label}</dt>
      <dd className={`text-card-title font-semibold tabular-nums${tone === "danger" ? "text-destructive" : ""}`}>
        {value}
      </dd>
    </div>
  )
}

function Toggle({ pressed, onChange, label }: { pressed: boolean; onChange: (v: boolean) => void; label: string }) {
  return (
    <Button
      type="button"
      size="sm"
      variant={pressed ? "secondary" : "ghost"}
      aria-pressed={pressed}
      onClick={() => onChange(!pressed)}
    >
      {label}
    </Button>
  )
}

function StepRow({
  step,
  n,
  slowest,
  documents,
}: {
  step: ChatStepRef
  n: number
  slowest: number
  documents: DocumentNames
}) {
  const { t } = useTranslation()
  const [open, setOpen] = useState(false)
  const panel = useId()
  const kind = KINDS[stepKind(step)]
  const outcome = OUTCOMES[stepOutcome(step)]
  const Icon = kind.icon
  const ms = step.duration_ms
  const args = argumentsText(step)
  const code = step.tool === "run_code" && typeof step.arguments.code === "string" ? step.arguments.code : null
  const output = step.output ? withoutSummary(step.output).trim() : ""
  return (
    <li className="animate-in rounded-md border bg-card duration-150 ease-out fade-in-0 slide-in-from-bottom-1 motion-reduce:animate-none">
      <button
        type="button"
        aria-expanded={open}
        aria-controls={panel}
        onClick={() => setOpen(!open)}
        className="flex w-full min-w-0 items-start gap-2.5 rounded-md px-3 py-2 text-left text-label hover:bg-muted/40 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
      >
        <ChevronRightIcon
          aria-hidden
          className={`mt-0.5 size-3.5 shrink-0 text-muted-foreground transition-transform motion-reduce:transition-none${open ? "rotate-90" : ""}`}
        />
        <span className="mt-0.5 w-5 shrink-0 text-right text-muted-foreground tabular-nums">{n}</span>
        <Icon aria-hidden className="mt-0.5 size-3.5 shrink-0 text-muted-foreground" />
        <span className="flex min-w-0 flex-1 flex-col gap-1">
          <span className="break-words">{stepLabel(step, documents)}</span>
          <span className="flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground">
            <span>{t(kind.label)}</span>
            <StatusBadge tone={outcome.tone}>
              {step.ok && !step.empty && step.count != null
                ? t("{{count}} kayıt", { count: step.count })
                : t(outcome.label)}
            </StatusBadge>
            {step.dry_run && <StatusBadge tone="warning">{t("Kuru")}</StatusBadge>}
          </span>
        </span>
        {ms != null && (
          <span className="flex w-14 shrink-0 flex-col items-end gap-1 text-xs text-muted-foreground tabular-nums sm:w-20">
            {durationText(ms, seconds)}
            {slowest > 0 && (
              <span aria-hidden className="h-1 w-full overflow-hidden rounded-full bg-muted">
                <span
                  className={`block h-full rounded-full ${ms === slowest && slowest >= 1000 ? "bg-warning" : "bg-primary/50"}`}
                  style={{ width: `${Math.max(4, Math.round((ms / slowest) * 100))}%` }}
                />
              </span>
            )}
          </span>
        )}
      </button>
      {open && (
        <div id={panel} className="flex flex-col gap-2 border-t px-3 py-3 text-label">
          {!step.ok && (
            <p className="rounded-md bg-destructive/10 px-3 py-2 text-destructive">
              {failureLabel(step.error)}
              {step.message && (
                <span className="mt-0.5 block font-mono text-xs break-words" translate="no">
                  {step.message}
                </span>
              )}
            </p>
          )}
          {args && <CodeBlock label={t("Girdiler")} code={args} className="max-h-60" />}
          {code && <CodeBlock label={t("Kod")} code={code} className="max-h-72" />}
          {output ? (
            <CodeBlock label={t("Sonuç")} code={output} className="max-h-80 whitespace-pre-wrap" />
          ) : (
            !step.pending &&
            !step.steps?.length && (
              <p className="text-xs text-muted-foreground">
                {t("Bu adımın sonucu gösterilmiyor (eski koşu ya da sonuç dönmeyen araç).")}
              </p>
            )
          )}
          {step.steps && step.steps.length > 0 && (
            <section aria-label={t("Alt adımlar")} className="flex flex-col gap-1.5">
              <h4 className="text-xs font-medium text-muted-foreground">{t("Alt adımlar")}</h4>
              <ol className="flex flex-col gap-1.5">
                {step.steps.map((c, i) => (
                  <StepRow key={i} step={c} n={i + 1} slowest={slowest} documents={documents} />
                ))}
              </ol>
            </section>
          )}
        </div>
      )}
    </li>
  )
}
