import { Link } from "@tanstack/react-router"
import { CheckIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { cn } from "cn"

import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { useOnboardingDismissed } from "../hooks/use-onboarding-dismissed"
import { onboardingSteps, progress, type OnboardingData, type OnboardingStep } from "../steps"

/** Genel bakışın üstünde "Başlarken". Hepsi tamamlanınca veya gizlenince görünmez. */
export function OnboardingCard({ tenantId, data }: { tenantId: string; data: OnboardingData }) {
  const { dismissed, dismiss } = useOnboardingDismissed(tenantId)
  const { t } = useTranslation()
  const steps = onboardingSteps(data)
  const { done, total, complete } = progress(steps)
  if (dismissed || complete) return null

  return (
    <section aria-labelledby="getting-started-title" className="flex flex-col gap-4 rounded-lg border bg-card p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 id="getting-started-title" className="text-card-title font-medium">
            {t("Başlarken")}
          </h2>
          <p className="mt-1 text-muted-foreground">
            {t("Üç adımda çalışan bir asistanın olur. {{done}}/{{total}} tamamlandı.", { done, total })}
          </p>
        </div>
        <Button variant="ghost" size="sm" onClick={dismiss}>
          {t("Kılavuzu gizle")}
        </Button>
      </div>
      <ol className="flex flex-col divide-y">
        {steps.map((step, i) => (
          <StepRow key={step.id} step={step} index={i + 1} />
        ))}
      </ol>
    </section>
  )
}

function StepRow({ step, index }: { step: OnboardingStep; index: number }) {
  const muted = step.status === "soon"
  const { t } = useTranslation()
  return (
    <li className="flex items-start gap-3 py-3 first:pt-0 last:pb-0">
      <span
        className={cn(
          "mt-0.5 flex size-6 shrink-0 items-center justify-center rounded-full border text-xs tabular-nums",
          step.status === "done" ? "border-success/30 bg-success/10 text-success" : "text-muted-foreground"
        )}
      >
        {step.status === "done" ? <CheckIcon className="size-3.5" aria-hidden="true" /> : index}
      </span>
      <div className={cn("flex min-w-0 flex-1 flex-col gap-0.5", muted && "text-muted-foreground")}>
        <span className={cn(step.status === "done" && "text-muted-foreground line-through")}>
          {t(step.title)}
          {step.status === "done" && <span className="sr-only"> {t("(tamamlandı)")}</span>}
        </span>
        <span className="text-label text-muted-foreground">{t(step.description)}</span>
      </div>
      <div className="shrink-0">
        {step.status === "soon" && <StatusBadge tone="neutral">{t("Yakında")}</StatusBadge>}
        {step.status === "todo" && step.id === "collection" && (
          <Button asChild size="sm" variant="outline">
            <Link to="/collections" search={{ create: true }}>
              {t("Koleksiyon oluştur")}
            </Link>
          </Button>
        )}
        {step.status === "todo" && step.id === "assistant" && (
          <Button asChild size="sm" variant="outline">
            <Link to="/assistants/catalog">{t("Asistan seç")}</Link>
          </Button>
        )}
        {step.status === "todo" && step.id === "key" && (
          <Button asChild size="sm">
            <Link to="/api-keys" search={{ create: true }}>
              {t("Anahtar oluştur")}
            </Link>
          </Button>
        )}
      </div>
    </li>
  )
}
