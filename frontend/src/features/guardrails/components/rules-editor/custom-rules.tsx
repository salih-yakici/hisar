/** Kelime ve kalıp kuralları: kuruma özgü bilgiler (gizli proje adı, müşteri kodu); tabandakiler salt okunur. */
import { useState } from "react"
import { PlusIcon, Trash2Icon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { cn } from "cn"

import { FormField } from "@/components/shared/form-field"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { entityActionValues } from "@/lib/api-types.gen"
import { formatNumber } from "@/lib/format"
import { ENTITY_ACTION } from "../../labels"
import { LABEL_MAX, RULE_KIND, RULE_KINDS, checkRule, type RuleError } from "../../schemas"
import type { GuardCustomRule } from "../../types"
import { ChoiceSelect } from "./choice-select"
import { FloorLock } from "./floor-lock"

export function CustomRules({
  rules,
  floorRules = [],
  max,
  onChange,
  canManage,
  error: listError,
}: {
  rules: GuardCustomRule[]
  floorRules?: GuardCustomRule[]
  max: number
  onChange: (next: GuardCustomRule[]) => void
  canManage: boolean
  error?: string
}) {
  const [draft, setDraft] = useState<GuardCustomRule>({ kind: "keyword", label: "", value: "", action: "mask" })
  const [error, setError] = useState<RuleError | null>(null)
  const { t } = useTranslation()
  const full = rules.length >= max
  const row = RULE_KIND[draft.kind]

  function add() {
    const checked = checkRule(draft, [...floorRules, ...rules])
    if ("error" in checked) {
      setError(checked.error)
      return
    }
    onChange([...rules, checked.rule])
    setDraft({ ...draft, label: "", value: "" })
    setError(null)
  }

  return (
    <section aria-labelledby="guard-custom" className="flex flex-col gap-3">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <div>
          <h3 id="guard-custom" className="text-base font-semibold">
            {t("Kelime ve kalıp kuralları")}
          </h3>
          <p className="text-sm text-muted-foreground">
            {t("Gizli proje adları, müşteri kodları gibi kuruma özgü bilgiler.")}
          </p>
        </div>
        <span className="text-xs text-muted-foreground tabular-nums">
          {t("{{count}} / {{max}}", { count: formatNumber(rules.length), max: formatNumber(max) })}
        </span>
      </div>

      {(floorRules.length > 0 || rules.length > 0) && (
        <ul className="flex flex-col divide-y rounded-lg border bg-card" aria-label={t("Kurallar")}>
          {floorRules.map((r) => (
            <RuleRow key={`floor-${r.kind}-${r.value}`} rule={r}>
              <StatusBadge tone={r.action === "block" ? "danger" : "neutral"}>{t(ENTITY_ACTION[r.action])}</StatusBadge>
              <FloorLock />
            </RuleRow>
          ))}
          {rules.map((r, i) => (
            <RuleRow key={`${r.kind}-${r.value}`} rule={r}>
              <ChoiceSelect
                value={r.action}
                options={entityActionValues}
                labels={ENTITY_ACTION}
                label={t("{{name}} eylemi", { name: r.label })}
                disabled={!canManage}
                onChange={(action) => onChange(rules.map((x, j) => (j === i ? { ...x, action } : x)))}
              />
              {canManage && (
                <Button
                  type="button"
                  variant="ghost"
                  size="icon"
                  aria-label={t("{{name}} kuralını sil", { name: r.label })}
                  onClick={() => onChange(rules.filter((_, j) => j !== i))}
                >
                  <Trash2Icon aria-hidden />
                </Button>
              )}
            </RuleRow>
          ))}
        </ul>
      )}
      {listError && <p className="text-xs text-destructive">{listError}</p>}

      {canManage && (
        <div className="flex flex-col gap-3 rounded-lg bg-secondary/50 p-4">
          <div role="group" aria-label={t("Kural türü")} className="flex gap-1 self-start rounded-lg bg-secondary p-1">
            {RULE_KINDS.map((kind) => (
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
                {t(RULE_KIND[kind].button)}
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
                  maxLength={LABEL_MAX}
                  placeholder={t(row.labelPlaceholder)}
                  onChange={(e) => setDraft({ ...draft, label: e.target.value })}
                  onKeyDown={(e) => {
                    if (e.key === "Enter") {
                      e.preventDefault()
                      add()
                    }
                  }}
                />
              )}
            </FormField>
            <FormField
              id="rule-value"
              label={t(row.valueLabel)}
              error={error ? t(error.key, error.values) : undefined}
              help={t(row.help, { example: row.example?.(draft.value.trim()) })}
            >
              {(aria) => (
                <Input
                  id="rule-value"
                  {...aria}
                  value={draft.value}
                  maxLength={row.maxLength}
                  className={cn(row.mono && "font-mono")}
                  placeholder={t(row.valuePlaceholder)}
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
              <ChoiceSelect
                value={draft.action}
                options={entityActionValues}
                labels={ENTITY_ACTION}
                label={t("Yeni kuralın eylemi")}
                onChange={(action) => setDraft({ ...draft, action })}
              />
              <Button type="button" variant="outline" onClick={add} disabled={full}>
                <PlusIcon aria-hidden /> {t("Ekle")}
              </Button>
            </div>
          </div>
          {full && (
            <p className="text-xs text-muted-foreground">
              {t("En fazla {{max}} kelime / kalıp kuralı.", { max: formatNumber(max) })}
            </p>
          )}
        </div>
      )}
    </section>
  )
}

function RuleRow({ rule: r, children }: { rule: GuardCustomRule; children: React.ReactNode }) {
  const { t } = useTranslation()
  return (
    <li className="flex flex-wrap items-center gap-x-3 gap-y-2 px-3 py-2.5">
      <StatusBadge tone="neutral">{t(RULE_KIND[r.kind].badge)}</StatusBadge>
      <span className="min-w-0 flex-1 basis-40 text-sm break-words">
        <span className="font-medium">{r.label}</span>
        <span className="text-muted-foreground"> · </span>
        <span className="font-mono text-label" translate="no">
          {r.value}
        </span>
      </span>
      {children}
    </li>
  )
}
