import { useState } from "react"
import { Link } from "@tanstack/react-router"
import { ChevronDownIcon, InfoIcon, TriangleAlertIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import type { DependencyIssue } from "@/features/assistants/api"
import { useAssistantDependencies } from "@/features/assistants/hooks/use-assistants"
import { issueKindValues } from "@/lib/api-types.gen"
import { enumMap } from "@/lib/enum-map"
import { k } from "@/lib/i18n"
import type { WizardStepId } from "@/features/assistants/wizard-steps"

/** Sorunun bulunduğu yer: taslak, üretim / test sürümü ya da değerlendirme seti. */
function where(issue: DependencyIssue, t: (key: string, o?: Record<string, unknown>) => string): string {
  switch (issue.target) {
    case "production":
      return t("Üretim v{{version}}", { version: issue.version })
    case "test":
      return t("Test v{{version}}", { version: issue.version })
    case "eval":
      return issue.case ? t("Değerlendirme · {{n}}. soru", { n: issue.case }) : t("Değerlendirme")
    default:
      return t("Taslak")
  }
}

const STEP = enumMap(issueKindValues)<WizardStepId>({
  connection_missing: "capabilities",
  connection_unapproved: "capabilities",
  write_tools_gone: "capabilities",
  auto_tool_stale: "capabilities",
  skill_missing: "capabilities",
  delegate_missing: "capabilities",
  delegate_unpublished: "capabilities",
  delegate_cycle: "capabilities",
  delegate_narrower_access: "capabilities",
  connection_narrower_access: "capabilities",
  voice_narrower_access: "capabilities",
  eval_tool_missing: "evaluate",
  eval_schema_changed: "evaluate",
})

/** Erişim daralması uyarıları (YT3 K9) arayüz dilinde; diğer türlerde sunucunun iletisi. */
const MESSAGE: Partial<Record<string, string>> = {
  connection_narrower_access: k(
    "“{{subject}}” bağlantısı bu asistandan daha dar bir gruba açık; bağlantının grubu dışındaki kişilerin sohbetinde bu sistemin araçları olmaz."
  ),
  voice_narrower_access: k(
    "Asistanın sesi bu asistandan daha dar bir gruba açık; sesin grubu dışındaki kişiler sesli görüşme başlatamaz."
  ),
}

export function DependencyList({
  issues,
  onStep,
}: {
  issues: DependencyIssue[]
  onStep?: (step: WizardStepId) => void
}) {
  const { t } = useTranslation()
  return (
    <ul className="flex flex-col gap-2">
      {issues.map((issue, i) => {
        const step = STEP[issue.kind]
        const message = MESSAGE[issue.kind]
        const Icon = issue.severity === "warning" ? TriangleAlertIcon : InfoIcon
        return (
          <li key={i} className="flex items-start gap-2 text-label">
            <Icon
              aria-label={issue.severity === "warning" ? t("Uyarı") : t("Bilgi")}
              className={`mt-0.5 size-4 shrink-0 ${issue.severity === "warning" ? "text-warning" : "text-muted-foreground"}`}
            />
            <span className="flex min-w-0 flex-col gap-0.5">
              <span className="break-words">{message ? t(message, { subject: issue.subject }) : issue.message}</span>
              <span className="flex flex-wrap gap-x-3 text-xs text-muted-foreground">
                <span>{where(issue, t)}</span>
                {onStep && step && (
                  <button
                    type="button"
                    onClick={() => onStep(step)}
                    className="rounded-sm font-medium text-primary outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
                  >
                    {step === "evaluate" ? t("Değerlendirmeye git") : t("Yeteneklere git")}
                  </button>
                )}
                {issue.kind === "voice_narrower_access" && (
                  <Link
                    to="/voice/library"
                    className="rounded-sm font-medium text-primary outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
                  >
                    {t("Ses kütüphanesine git")}
                  </Link>
                )}
                {issue.kind.startsWith("connection_") && (
                  <Link
                    to="/tools"
                    search={{ tab: "connections" }}
                    className="rounded-sm font-medium text-primary outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
                  >
                    {t("Bağlantılara git")}
                  </Link>
                )}
              </span>
            </span>
          </li>
        )
      })}
    </ul>
  )
}

/** Asistan sayfasının üstünde (ADR-049): bağımlılık sorunları. Çalışan asistan durmaz; şerit görünür kılar. */
export function DependencyStrip({
  assistantId,
  onStep,
}: {
  assistantId: string
  onStep: (step: WizardStepId) => void
}) {
  const { t } = useTranslation()
  const [open, setOpen] = useState(false)
  const issues = useAssistantDependencies(assistantId)
  if (!issues.data?.length) return null
  const warnings = issues.data.filter((i) => i.severity === "warning").length
  const infos = issues.data.length - warnings
  const tone = warnings ? "border-warning/30 bg-warning/10" : "bg-secondary/60"
  return (
    <section aria-label={t("Bağımlılık uyarıları")} className={`mb-4 rounded-xl border p-3 ${tone}`}>
      <button
        type="button"
        aria-expanded={open}
        onClick={() => setOpen((x) => !x)}
        className="flex w-full items-center gap-2 rounded-sm text-left text-sm font-medium outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
      >
        {warnings ? (
          <TriangleAlertIcon aria-hidden className="size-4 shrink-0 text-warning" />
        ) : (
          <InfoIcon aria-hidden className="size-4 shrink-0 text-muted-foreground" />
        )}
        <span className="flex-1">
          {warnings
            ? t("Bağlı olduğu şeylerden {{count}} tanesi değişti; asistan eksik çalışabilir.", { count: warnings })
            : t("{{count}} bilgi notu", { count: infos })}
        </span>
        <ChevronDownIcon
          aria-hidden
          className={`size-4 shrink-0 transition-[rotate] duration-150 motion-reduce:transition-none ${open ? "rotate-180" : ""}`}
        />
      </button>
      {open && (
        <div className="mt-3 border-t pt-3">
          <DependencyList issues={issues.data} onStep={onStep} />
        </div>
      )}
    </section>
  )
}

/** Yayın / üretime alma penceresinde: yayınlanacak tanımın sorunları (engellemez). */
export function DependencySection({
  assistantId,
  open,
  target,
}: {
  assistantId: string
  open: boolean
  target: "draft" | "test"
}) {
  const { t } = useTranslation()
  const issues = useAssistantDependencies(assistantId, open)
  const shown = (issues.data ?? []).filter((i) => i.target === target || i.target === "eval")
  if (shown.length === 0) return null
  return (
    <section className="flex flex-col gap-2 rounded-lg border border-warning/30 bg-warning/10 p-3">
      <h3 className="text-sm font-medium">{t("Bağımlılık uyarıları")}</h3>
      <p className="text-label text-muted-foreground">
        {t("Yayını engellemez; ama bu sürüm aşağıdakiler olmadan çalışır.")}
      </p>
      <DependencyList issues={shown} />
    </section>
  )
}
