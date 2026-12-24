/** Plan kartı ve plan adımının okunması (PY, docs/03 › Çalıştırmalar › Plan adımı): `write_todos` adımının maddeleri
 * (içerik, durum, beceri, zorunluluk, sonuç) ve varsayımları; netleştirme adımının (`clarify`) soruları. */
import { CircleCheckIcon, CircleDotIcon, CircleIcon, CircleXIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { cn } from "cn"
import { StatusBadge, type StatusTone } from "@/components/shared/status-badge"
import type { ChatStepRef } from "@/lib/chat/types"
import { k } from "@/lib/i18n"
import { isRecord, oneOf } from "@/lib/lookup"

/** Plan adımının adı (dış sözleşme): plan koşuda tek `write_todos` adımıdır, her güncelleme planın tamamını taşır. */
export const PLAN_TOOL = "write_todos"
/** Netleştirme turunun adımı: en çok üç soru ve her birinin önerilen varsayılanı (PY kabul 4). */
export const CLARIFY_TOOL = "clarify"

const PLAN_STATUSES = ["pending", "in_progress", "completed"] as const
/** Biten adımın sonucu (sunucunun alanı; `steps[].arguments` serbest sözlük olduğu için üretilen değer kümesi yok). */
const PLAN_OUTCOMES = ["done", "partial", "failed", "needs_user"] as const
type PlanOutcome = (typeof PLAN_OUTCOMES)[number]

/** Kartta rozetle gösterilen sonuçlar; `done` tamam işaretiyle yeter. */
const OUTCOME_BADGES: Record<Exclude<PlanOutcome, "done">, { label: string; tone: StatusTone }> = {
  partial: { label: k("Kısmen yapıldı"), tone: "warning" },
  failed: { label: k("Yapılamadı"), tone: "danger" },
  needs_user: { label: k("Senden bilgi gerekiyor"), tone: "warning" },
}

/** Genel adımın beceri adı: kartta ayrıca yazılmaz. */
const GENERAL_SKILL = "general"

type PlanItem = {
  content: string
  status: (typeof PLAN_STATUSES)[number]
  skill?: string
  required?: boolean
  outcome?: PlanOutcome
}
type Plan = { items: PlanItem[]; assumptions: string[] }
type ClarifyQuestion = { question: string; default: string }

const strings = (value: unknown): string[] =>
  Array.isArray(value) ? value.filter((x): x is string => typeof x === "string" && x.trim() !== "") : []

/** Araç argümanındaki plan maddeleri (`write_todos.todos`, bilinmeyen JSON); dizi değilse null, bozuk madde atlanır,
 * bilinmeyen ek alan yok sayılır (ekleme türünde sözleşme). */
export function planItems(todos: unknown): PlanItem[] | null {
  if (!Array.isArray(todos)) return null
  return todos.flatMap((x: unknown): PlanItem[] => {
    if (!isRecord(x) || typeof x.content !== "string" || typeof x.status !== "string") return []
    if (!oneOf(PLAN_STATUSES, x.status)) return []
    return [
      {
        content: x.content,
        status: x.status,
        ...(typeof x.skill === "string" && x.skill && { skill: x.skill }),
        ...(x.required === true && { required: true }),
        ...(typeof x.outcome === "string" && oneOf(PLAN_OUTCOMES, x.outcome) && { outcome: x.outcome }),
      },
    ]
  })
}

/** Plan adımının ya da plan onayı isteminin argümanları → plan (maddeler ve varsayımlar); maddeler yoksa null. */
export function planOf(args: Record<string, unknown>): Plan | null {
  const items = planItems(args.todos)
  return items ? { items, assumptions: strings(args.assumptions) } : null
}

/** Adımlardaki son plan (yoksa null): plan güncellendikçe aynı kart yenilenir. */
export function latestPlan(steps: ChatStepRef[]): Plan | null {
  for (let i = steps.length - 1; i >= 0; i--) {
    const plan = steps[i].tool === PLAN_TOOL ? planOf(steps[i].arguments) : null
    if (plan) return plan
  }
  return null
}

/** Netleştirme adımının soruları (`clarify.questions`); gömülü pencerede ve mühürlü ajanda boş gelir. */
export function clarifyQuestions(value: unknown): ClarifyQuestion[] {
  if (!Array.isArray(value)) return []
  return value.flatMap((x: unknown) =>
    isRecord(x) && typeof x.question === "string" && x.question.trim()
      ? [{ question: x.question, default: typeof x.default === "string" ? x.default : "" }]
      : []
  )
}

function ItemIcon({ item, live }: { item: PlanItem; live?: boolean }) {
  if (item.outcome === "failed")
    return <CircleXIcon aria-hidden className="mt-0.5 size-3.5 shrink-0 text-destructive" />
  if (item.status === "completed")
    return <CircleCheckIcon aria-hidden className="mt-0.5 size-3.5 shrink-0 text-success" />
  if (item.status === "in_progress")
    return (
      <CircleDotIcon
        aria-hidden
        className={cn("mt-0.5 size-3.5 shrink-0 text-primary", live && "animate-pulse motion-reduce:animate-none")}
      />
    )
  return <CircleIcon aria-hidden className="mt-0.5 size-3.5 shrink-0 text-muted-foreground" />
}

export function PlanCard({ plan, live }: { plan: Plan; live?: boolean }) {
  const { t } = useTranslation()
  const { items, assumptions } = plan
  const done = items.filter((i) => i.status === "completed").length
  return (
    <section aria-label={t("Plan")} className="flex flex-col gap-1.5 rounded-md border bg-muted/30 px-3 py-2">
      <span className="flex items-center justify-between text-label font-medium">
        {t("Plan")}
        <span className="font-normal text-muted-foreground tabular-nums">
          {t("{{done}}/{{count}} tamam", { done, count: items.length })}
        </span>
      </span>
      <ol className="flex flex-col gap-1 text-label">
        {items.map((item, i) => {
          const badge = item.outcome && item.outcome !== "done" ? OUTCOME_BADGES[item.outcome] : null
          const crossed = item.status === "completed" && (!item.outcome || item.outcome === "done")
          return (
            <li key={i} className="flex items-start gap-2 break-words">
              <ItemIcon item={item} live={live} />
              <span className="flex min-w-0 flex-wrap items-center gap-x-1.5 gap-y-1">
                <span className={crossed ? "text-muted-foreground line-through" : undefined}>
                  <span className="sr-only">
                    {item.status === "completed"
                      ? t("Tamam: ")
                      : item.status === "in_progress"
                        ? t("Sürüyor: ")
                        : t("Bekliyor: ")}
                  </span>
                  {item.content}
                </span>
                {item.required && <StatusBadge tone="neutral">{t("Zorunlu")}</StatusBadge>}
                {badge && <StatusBadge tone={badge.tone}>{t(badge.label)}</StatusBadge>}
                {item.skill && item.skill !== GENERAL_SKILL && (
                  <span className="font-mono text-xs text-muted-foreground" translate="no">
                    {item.skill}
                  </span>
                )}
              </span>
            </li>
          )
        })}
      </ol>
      {assumptions.length > 0 && (
        <div className="flex flex-col gap-0.5 border-t pt-1.5 text-label">
          <span className="text-xs font-medium text-muted-foreground">{t("Varsayımlar")}</span>
          <ul className="flex list-disc flex-col gap-0.5 pl-4">
            {assumptions.map((a, i) => (
              <li key={i} className="break-words">
                {a}
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  )
}

/** Netleştirme adımının soruları ve önerilen varsayılanları (adım listesinde, `StepItems`). */
export function ClarifyList({ questions }: { questions: ClarifyQuestion[] }) {
  const { t } = useTranslation()
  if (questions.length === 0) return null
  return (
    <ol className="mt-0.5 mb-1 flex list-decimal flex-col gap-0.5 pl-4 text-foreground">
      {questions.map((q, i) => (
        <li key={i} className="break-words">
          {q.question}
          {q.default && (
            <span className="text-muted-foreground"> — {t("önerilen: {{value}}", { value: q.default })}</span>
          )}
        </li>
      ))}
    </ol>
  )
}
