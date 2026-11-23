/** Kurumun kendi kuralları: kelime ve kalıp listesi. */
import { useState } from "react"
import { PlusIcon, Trash2Icon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { cn } from "cn"
import { FormField } from "@/components/shared/form-field"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { checkRule, templateExample } from "@/features/guardrails/schemas"
import type { CustomRule } from "../../types"
import { ActionSelect } from "@/features/guardrails/components/guardrails-panel/controls-parts"

export function CustomRules({
  rules,
  max,
  onChange,
  canManage,
}: {
  rules: CustomRule[]
  max: number
  onChange: (next: CustomRule[]) => void
  canManage: boolean
}) {
  const [draft, setDraft] = useState<CustomRule>({ kind: "keyword", label: "", value: "", action: "MASK" })
  const [error, setError] = useState<string | null>(null)
  const { t } = useTranslation()
  const full = rules.length >= max

  function add() {
    const checked = checkRule(draft, rules)
    if ("error" in checked) {
      setError(checked.error)
      return
    }
    onChange([...rules, checked.rule])
    setDraft({ ...draft, label: "", value: "" })
    setError(null)
  }

  return (
    <section aria-labelledby="guard-custom" className="flex flex-col gap-3 rounded-xl border bg-card p-5 shadow-xs">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <div>
          <h2 id="guard-custom" className="text-base font-semibold">
            {t("Kurumunun kuralları")}
          </h2>
          <p className="text-sm text-muted-foreground">
            {t("Gizli proje adları, müşteri kodları gibi kuruma özgü bilgiler.")}
          </p>
        </div>
        <span className="text-xs text-muted-foreground tabular-nums">
          {rules.length}/{max}
        </span>
      </div>

      {rules.length > 0 && (
        <ul className="flex flex-col divide-y rounded-lg border" aria-label={t("Kurallar")}>
          {rules.map((r, i) => (
            <li key={`${r.kind}-${r.value}`} className="flex flex-wrap items-center gap-x-3 gap-y-2 px-3 py-2.5">
              <StatusBadge tone="neutral">{r.kind === "keyword" ? t("Kelime") : t("Kalıp")}</StatusBadge>
              <span className="min-w-0 flex-1 basis-40 text-sm break-words">
                <span className="font-medium">{r.label}</span>
                <span className="text-muted-foreground"> · </span>
                <span className="font-mono text-label" translate="no">
                  {r.value}
                </span>
              </span>
              <ActionSelect
                value={r.action}
                label={t("{{name}} eylemi", { name: r.label })}
                onChange={(action) => onChange(rules.map((x, j) => (j === i ? { ...x, action } : x)))}
              />
              <Button
                type="button"
                variant="ghost"
                size="icon"
                aria-label={t("{{name}} kuralını sil", { name: r.label })}
                onClick={() => onChange(rules.filter((_, j) => j !== i))}
              >
                <Trash2Icon aria-hidden />
              </Button>
            </li>
          ))}
        </ul>
      )}

      {canManage && (
        <div className="flex flex-col gap-3 rounded-lg bg-secondary/50 p-4">
          <div role="group" aria-label={t("Kural türü")} className="flex gap-1 self-start rounded-lg bg-secondary p-1">
            {(["keyword", "pattern"] as const).map((kind) => (
              <button
                key={kind}
                type="button"
                aria-pressed={draft.kind === kind}
                onClick={() => setDraft({ ...draft, kind })}
                className={cn(
                  "h-8 rounded-md px-3 text-sm transition-[background-color,color,box-shadow] duration-150 outline-none focus-visible:ring-3 focus-visible:ring-ring/50",
                  draft.kind === kind ? "bg-card font-medium shadow-xs" : "text-muted-foreground hover:text-foreground"
                )}
              >
                {kind === "keyword" ? t("Kelime / ifade") : t("Kalıp")}
              </button>
            ))}
          </div>
          <div className="grid gap-3 sm:grid-cols-[minmax(0,1fr)_minmax(0,1.4fr)_auto] sm:items-start">
            <FormField id="rule-label" label={t("Etiket")}>
              {(aria) => (
                <Input
                  id="rule-label"
                  {...aria}
                  value={draft.label}
                  maxLength={24}
                  placeholder={draft.kind === "keyword" ? t("Gizli proje") : t("Müşteri kodu")}
                  onChange={(e) => setDraft({ ...draft, label: e.target.value })}
                />
              )}
            </FormField>
            <FormField
              id="rule-value"
              label={draft.kind === "keyword" ? t("Kelime ya da ifade") : t("Kalıp")}
              error={error ?? undefined}
              help={
                draft.kind === "keyword"
                  ? t("Büyük/küçük harf fark etmez; geçtiği her yerde yakalanır.")
                  : t("# rakam, ? harf. Örnek: {{example}}", {
                      example: draft.value.trim()
                        ? `${draft.value.trim()} → ${templateExample(draft.value.trim())}`
                        : "MÜŞ-#### → MÜŞ-7777",
                    })
              }
            >
              {(aria) => (
                <Input
                  id="rule-value"
                  {...aria}
                  value={draft.value}
                  maxLength={draft.kind === "keyword" ? 80 : 40}
                  className={cn(draft.kind === "pattern" && "font-mono")}
                  placeholder={draft.kind === "keyword" ? t("Proje Kartal") : "MÜŞ-####"}
                  onChange={(e) => setDraft({ ...draft, value: e.target.value })}
                  onKeyDown={(e) => {
                    if (e.key === "Enter") {
                      e.preventDefault()
                      add()
                    }
                  }}
                />
              )}
            </FormField>
            <div className="flex items-end gap-2 sm:pt-[22px]">
              <ActionSelect
                value={draft.action}
                label={t("Yeni kuralın eylemi")}
                onChange={(action) => setDraft({ ...draft, action })}
              />
              <Button type="button" variant="outline" onClick={add} disabled={full}>
                <PlusIcon aria-hidden /> {t("Ekle")}
              </Button>
            </div>
          </div>
          {full && <p className="text-xs text-muted-foreground">{t("Kural sınırı dolu.")}</p>}
        </div>
      )}
    </section>
  )
}
