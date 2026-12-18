/** Plan kartı ve plan adımının okunması (AM2): `write_todos` adımının maddeleri (steps.tsx'ten taşındı). */
import { CircleCheckIcon, CircleDotIcon, CircleIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import type { ChatStepRef } from "@/lib/chat/types"
import { isRecord, oneOf } from "@/lib/lookup"

/** Plan aracı (TodoListMiddleware, AM2): modelin yapılacaklar listesi; her güncelleme listenin tamamını taşır. */
export const PLAN_TOOL = "write_todos"
type PlanItem = { content: string; status: "pending" | "in_progress" | "completed" }

const PLAN_STATUSES = ["pending", "in_progress", "completed"] as const

/** Araç argümanındaki plan (`write_todos.todos`, bilinmeyen JSON); dizi değilse null, bozuk madde atlanır. */
export function planItems(todos: unknown): PlanItem[] | null {
  if (!Array.isArray(todos)) return null
  return todos.flatMap((x: unknown) =>
    isRecord(x) && typeof x.content === "string" && typeof x.status === "string" && oneOf(PLAN_STATUSES, x.status)
      ? [{ content: x.content, status: x.status }]
      : []
  )
}

/** Adımlardaki son plan (yoksa null): plan güncellendikçe aynı kart yenilenir. */
export function latestPlan(steps: ChatStepRef[]): PlanItem[] | null {
  for (let i = steps.length - 1; i >= 0; i--) {
    const plan = steps[i].tool === PLAN_TOOL ? planItems(steps[i].arguments.todos) : null
    if (plan) return plan
  }
  return null
}

export function PlanCard({ items, live }: { items: PlanItem[]; live?: boolean }) {
  const { t } = useTranslation()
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
        {items.map((item, i) => (
          <li key={i} className="flex items-start gap-2 break-words">
            {item.status === "completed" ? (
              <CircleCheckIcon aria-hidden className="mt-0.5 size-3.5 shrink-0 text-success" />
            ) : item.status === "in_progress" ? (
              <CircleDotIcon
                aria-hidden
                className={`mt-0.5 size-3.5 shrink-0 text-primary${live ? "animate-pulse motion-reduce:animate-none" : ""}`}
              />
            ) : (
              <CircleIcon aria-hidden className="mt-0.5 size-3.5 shrink-0 text-muted-foreground" />
            )}
            <span className={item.status === "completed" ? "text-muted-foreground line-through" : undefined}>
              <span className="sr-only">
                {item.status === "completed"
                  ? t("Tamam: ")
                  : item.status === "in_progress"
                    ? t("Sürüyor: ")
                    : t("Bekliyor: ")}
              </span>
              {item.content}
            </span>
          </li>
        ))}
      </ol>
    </section>
  )
}
