/** Çalıştırma adımları: araç adımları, başarısız ve boş dönen bağlı sistemler (ADR-031). */
import { Fragment, useState } from "react"
import { LinkIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import { startAccountLink } from "@/lib/account-link/api"
import { withoutSummary } from "@/lib/answer-format"
import type { ChatStepRef } from "@/lib/chat/types"
import { errorMessage } from "@/lib/errors"
import { CLARIFY_TOOL, ClarifyList, clarifyQuestions } from "./plan-card"
import { currentStep, failureLabel, stepLabel } from "./step-labels"
import type { DocumentNames } from "./step-labels"

export function Steps({ steps, documents }: { steps: ChatStepRef[]; documents?: DocumentNames }) {
  const { t } = useTranslation()
  return (
    <details className="text-label text-muted-foreground">
      <summary className="w-fit cursor-pointer select-none hover:text-foreground">
        {t("{{count}} adım attı", { count: steps.length })}
      </summary>
      <StepItems steps={steps} documents={documents} />
    </details>
  )
}
/** Adım listesi (sohbet ve değerlendirme sonucu): araç, girdi, sonuç; alt asistanın adımları iç içe (ADR-047). */
export function StepItems({ steps, documents }: { steps: ChatStepRef[]; documents?: DocumentNames }) {
  const { t } = useTranslation()
  return (
    <ol className="mt-1 flex flex-col gap-0.5 pl-4">
      {steps.map(currentStep).map((s, i) => (
        <li
          key={i}
          className="animate-in list-decimal break-words duration-150 ease-out fade-in-0 slide-in-from-bottom-1 motion-reduce:animate-none"
        >
          {s.dry_run && (
            <span className="mr-1.5 rounded bg-warning/15 px-1.5 py-px text-2xs font-semibold tracking-wide text-warning">
              {t("KURU")}
            </span>
          )}
          {stepLabel(s, documents)}
          {!s.ok && ` — ${failureLabel(s.error)}`}
          {!s.ok && s.message && `: “${s.message}”`}
          {s.ok && s.empty && s.tool !== "search_tools" && ` — ${t("sonuç boş")}`}
          {s.ok &&
            !s.empty &&
            s.count != null &&
            s.tool !== "search_tools" &&
            ` — ${t("{{count}} kayıt", { count: s.count })}`}
          {s.tool === "run_code" && typeof s.arguments.code === "string" && (
            <div className="mt-1 mb-1 flex flex-col gap-1">
              <pre className="max-h-48 overflow-auto rounded-md border bg-muted/40 p-2 font-mono text-xs whitespace-pre-wrap text-foreground">
                {s.arguments.code}
              </pre>
              {s.output && (
                <pre
                  aria-label={t("Çıktı")}
                  className="max-h-48 overflow-auto rounded-md border bg-card p-2 font-mono text-xs whitespace-pre-wrap"
                >
                  {withoutSummary(s.output).trim()}
                </pre>
              )}
            </div>
          )}
          {s.tool === CLARIFY_TOOL && <ClarifyList questions={clarifyQuestions(s.arguments.questions)} />}
          {s.steps && s.steps.length > 0 && <StepItems steps={s.steps} documents={documents} />}
          {s.tool.startsWith("mcp:") && Object.keys(s.arguments).length > 0 && (
            <dl className="mt-0.5 mb-1 grid grid-cols-[auto_minmax(0,1fr)] gap-x-2 font-mono text-xs" translate="no">
              {Object.entries(s.arguments).map(([k, v]) => (
                <Fragment key={k}>
                  <dt className="text-muted-foreground">{k}:</dt>
                  <dd className="break-all text-foreground">{typeof v === "string" ? v : JSON.stringify(v)}</dd>
                </Fragment>
              ))}
            </dl>
          )}
        </li>
      ))}
    </ol>
  )
}
/** Bağlı sisteme (MCP) ulaşılamadıysa adımlar kapalıyken de görünsün: cevap o sistem olmadan verildi. */
export function FailedSystems({ steps }: { steps: ChatStepRef[] }) {
  const { t } = useTranslation()
  const failed = new Map<
    string,
    { error: string | null | undefined; message: string | null | undefined; link?: string | null }
  >()
  for (const s of steps) {
    if (s.tool.startsWith("mcp:") && !s.ok && s.error !== "rejected")
      failed.set(s.tool.slice(4).split("/")[0], { error: s.error, message: s.message, link: s.link })
  }
  if (failed.size === 0) return null
  return (
    <ul className="flex flex-col gap-1 rounded-md bg-warning/10 px-3 py-2 text-label">
      {[...failed].map(([name, { error, message, link }]) => (
        <li key={name} className="break-words">
          {error === "auth_required" && link ? (
            <LinkAccount name={name} slug={link} />
          ) : error === "policy_denied" ? (
            t("{{name}}: kurum kuralı bu işlemi engelledi.", { name })
          ) : (
            t("{{name}}: {{reason}}. Cevap bu sistemin verisi olmadan verildi.", {
              name,
              reason: failureLabel(error),
            })
          )}
          {message && error === "policy_denied" ? (
            <span className="mt-0.5 block text-xs text-muted-foreground">{t("Kural: {{message}}", { message })}</span>
          ) : (
            message && (
              <span className="mt-0.5 block font-mono text-xs text-muted-foreground" translate="no">
                {t("Sistemin hatası: {{message}}", { message })}
              </span>
            )
          )}
        </li>
      ))}
    </ul>
  )
}
/** Kullanıcı kipindeki bağlantı (ADR-072): kullanıcı kendi hesabını bağlamadan araç çalışmaz. */
function LinkAccount({ name, slug }: { name: string; slug: string }) {
  const { t } = useTranslation()
  const [busy, setBusy] = useState(false)
  const go = async () => {
    setBusy(true)
    try {
      await startAccountLink({ connection_slug: slug })
    } catch (e) {
      toast.error(errorMessage(e))
      setBusy(false)
    }
  }
  return (
    <span className="flex flex-wrap items-center gap-x-3 gap-y-1.5">
      <span>
        {t("{{name}} işlemleri senin hesabınla yapılır; önce hesabını bağla, sonra isteğini yinele.", { name })}
      </span>
      <Button size="sm" variant="outline" onClick={() => void go()} disabled={busy}>
        <LinkIcon aria-hidden /> {busy ? t("Yönlendiriliyor…") : t("{{name}} hesabını bağla", { name })}
      </Button>
    </span>
  )
}
/** Bağlı sistem boş sonuç döndüyse adımlar kapalıyken de görünsün: kullanıcı sorgunun boş döndüğünü bilir. */
export function EmptySystems({ steps }: { steps: ChatStepRef[] }) {
  const { t } = useTranslation()
  const names = [
    ...new Set(steps.filter((s) => s.tool.startsWith("mcp:") && s.ok && s.empty).map((s) => s.tool.slice(4))),
  ]
  if (names.length === 0) return null
  return (
    <p className="text-label text-muted-foreground">
      {t("Bağlı sistem boş sonuç döndü: {{names}}. Sorguyu görmek için adımları aç.", { names: names.join(", ") })}
    </p>
  )
}
