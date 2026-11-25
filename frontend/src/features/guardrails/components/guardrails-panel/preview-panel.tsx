/** Önizleme: örnek metinde maskeleme ve engel. */
import { useEffect, useEffectEvent, useRef, useState } from "react"
import { EyeIcon } from "lucide-react"
import { Trans, useTranslation } from "react-i18next"
import { FormField } from "@/components/shared/form-field"
import { StatusBadge } from "@/components/shared/status-badge"
import { Textarea } from "@/components/ui/textarea"
import { errorMessage } from "@/lib/errors"
import { usePreviewGuardrails } from "@/features/guardrails/hooks/use-guardrails"
import type { GuardrailPreview, GuardrailsInput } from "@/features/guardrails/types"
import { SAMPLE } from "@/features/guardrails/components/guardrails-panel"

/** Yazma durunca önizleme istenir (her tuşta değil). */
const SETTLE_MS = 400

export function PreviewPanel({ settings }: { settings: GuardrailsInput }) {
  const { t } = useTranslation()
  const [text, setText] = useState(() => t(SAMPLE))
  const [result, setResult] = useState<GuardrailPreview | null>(null)
  const [failed, setFailed] = useState<unknown>(null)
  const preview = usePreviewGuardrails()
  const latest = useRef(0)
  const { mutateAsync } = preview
  const key = JSON.stringify(settings)

  // İstek o anki ayarlarla; etki ayarların içeriği (key) ya da metin değişince yeniden kurulur
  const request = useEffectEvent((id: number) => {
    if (!text.trim()) return
    mutateAsync({ settings, text })
      .then((r) => {
        if (id === latest.current) {
          setResult(r)
          setFailed(null)
        }
      })
      .catch((e: unknown) => {
        if (id === latest.current) setFailed(e)
      })
  })
  useEffect(() => {
    const id = ++latest.current
    const timer = setTimeout(() => request(id), SETTLE_MS)
    return () => clearTimeout(timer)
  }, [key, text])

  return (
    <aside
      aria-labelledby="guard-try"
      className="flex min-w-0 flex-col gap-4 self-start rounded-xl border bg-card p-5 shadow-xs xl:sticky xl:top-20"
    >
      <h2 id="guard-try" className="flex items-center gap-2 text-base font-semibold">
        <EyeIcon aria-hidden className="size-4 text-muted-foreground" /> {t("Metni dene")}
      </h2>
      <p className="text-xs text-muted-foreground">{t("Kaydetmeden, formdaki ayarlarla. Metin saklanmaz.")}</p>
      <FormField id="guard-text" label={t("Örnek metin")}>
        {(aria) => (
          <Textarea
            id="guard-text"
            {...aria}
            rows={6}
            maxLength={4000}
            value={text}
            onChange={(e) => setText(e.target.value)}
          />
        )}
      </FormField>
      <div className="flex flex-col gap-2" aria-live="polite">
        <span className="text-sm font-medium">{t("Modele giden")}</span>
        {failed != null ? (
          <p className="text-sm text-destructive">{errorMessage(failed)}</p>
        ) : !result ? (
          <p className="text-sm text-muted-foreground">{t("Hazırlanıyor…")}</p>
        ) : result.blocked_by ? (
          <p className="rounded-lg border border-destructive/30 bg-destructive/5 p-3 text-sm text-destructive">
            <Trans
              i18nKey="İstek engellenir: <b>{{rule}}</b> kuralı."
              values={{ rule: result.blocked_by }}
              components={{ b: <span className="font-medium" /> }}
            />
          </p>
        ) : (
          <p className="rounded-lg border bg-secondary/50 p-3 text-sm break-words whitespace-pre-line">
            <MaskedText text={result.text} />
          </p>
        )}
        {result && result.findings.length > 0 && failed == null && (
          <ul className="flex flex-wrap gap-1.5" aria-label={t("Bulunanlar")}>
            {result.findings.map((f) => (
              <li key={f.label}>
                <StatusBadge tone={f.action === "BLOCK" ? "danger" : "warning"}>
                  {f.label} × {f.count}
                </StatusBadge>
              </li>
            ))}
          </ul>
        )}
        {!settings.enabled && (
          <p className="text-xs text-muted-foreground">{t("Koruma kapalıyken metin değiştirilmeden gider.")}</p>
        )}
      </div>
    </aside>
  )
}
/** Maskeleme etiketlerini ([TCKN_REDACTED], [KEYWORD_REDACTED]) vurgular. */
function MaskedText({ text }: { text: string }) {
  const parts = text.split(/(\[[A-Z0-9_]{2,24}_REDACTED\])/)
  return (
    <>
      {parts.map((p, i) =>
        i % 2 === 1 ? (
          <mark key={i} className="rounded-sm bg-warning/15 px-1 font-mono text-xs text-warning">
            {p}
          </mark>
        ) : (
          p
        )
      )}
    </>
  )
}
