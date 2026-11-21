import { useState } from "react"
import type { KeyboardEvent } from "react"
import { XIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { useGroupChoices } from "@/lib/group-choices/hooks"
import { isGroupPath } from "@/lib/groups"
import { useGroupLimits } from "@/lib/tenant-limits/hooks"

/**
 * Grup seçici (YT3): Ayarlar › Gruplar'daki yollardan seçilir (yazdıkça öneri), seçilenler çıkarılabilir çip.
 * Grup listesi okunamazsa (yetki yok) yol elle yazılır; biçim burada, varlık sunucuda denetlenir. Sınır kurumun
 * `resource_groups_max` kısıtı (sunucu da uygular); `max` verilirse o.
 */
export function GroupPicker({
  id,
  label,
  help,
  value,
  onChange,
  disabled = false,
  max: maxProp,
  error,
}: {
  id: string
  label: string
  help?: string
  value: string[]
  onChange: (groups: string[]) => void
  disabled?: boolean
  max?: number
  error?: string
}) {
  const { t } = useTranslation()
  const limits = useGroupLimits()
  const max = maxProp ?? limits.resourceGroupsMax
  const choices = useGroupChoices(!disabled)
  const [text, setText] = useState("")
  const [problem, setProblem] = useState<string | null>(null)
  const options = choices.names.filter((n) => !value.includes(n))

  const add = () => {
    const name = text
      .trim()
      .toLowerCase()
      .replace(/^\/+|\/+$/g, "")
    if (!name) return
    if (!isGroupPath(name)) {
      setProblem(t("Grup yolu küçük harf, rakam, - ve _ ile yazılır; alt grup / ile (departman/finans)."))
      return
    }
    if (value.length >= max && !value.includes(name)) {
      setProblem(t("En fazla {{n}} grup.", { n: max }))
      return
    }
    if (!value.includes(name)) onChange([...value, name])
    setText("")
    setProblem(null)
  }
  const onKeyDown = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "Enter") {
      e.preventDefault()
      add()
    }
  }
  const message = problem ?? error
  const unknown = value.filter((g) => choices.names.length > 0 && !choices.names.includes(g))
  const describedBy = [help && `${id}-help`, message && `${id}-error`].filter(Boolean).join(" ") || undefined

  return (
    <div className="flex flex-col gap-1.5">
      <Label htmlFor={id}>{label}</Label>
      {value.length > 0 && (
        <ul className="flex flex-wrap gap-1.5" aria-label={t("Seçili gruplar: {{label}}", { label })}>
          {value.map((g) => (
            <li
              key={g}
              className="inline-flex h-7 max-w-full items-center gap-1 rounded-full border bg-muted/40 pr-1 pl-2.5 text-xs"
            >
              <span className="truncate font-mono" translate="no">
                {g}
              </span>
              {!disabled && (
                <button
                  type="button"
                  onClick={() => onChange(value.filter((x) => x !== g))}
                  className="inline-flex size-6 shrink-0 items-center justify-center rounded-full text-muted-foreground outline-none hover:bg-muted hover:text-foreground focus-visible:ring-3 focus-visible:ring-ring/50"
                  aria-label={t("“{{name}}” grubunu çıkar", { name: g })}
                >
                  <XIcon aria-hidden className="size-3.5" />
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
      {!disabled && (
        <div className="flex gap-2">
          <Input
            id={id}
            list={`${id}-list`}
            value={text}
            autoComplete="off"
            spellCheck={false}
            translate="no"
            className="font-mono"
            placeholder={choices.names.length ? t("Grup seç ya da yolunu yaz…") : t("ör. departman/finans…")}
            aria-invalid={!!message}
            aria-describedby={describedBy}
            onChange={(e) => (setText(e.target.value), setProblem(null))}
            onKeyDown={onKeyDown}
          />
          <datalist id={`${id}-list`}>
            {options.map((n) => (
              <option key={n} value={n} />
            ))}
          </datalist>
          <Button type="button" variant="outline" onClick={add} disabled={!text.trim()}>
            {t("Ekle")}
          </Button>
        </div>
      )}
      {help && !message && (
        <p id={`${id}-help`} className="text-xs text-muted-foreground">
          {help}
        </p>
      )}
      {unknown.length > 0 && !message && (
        <p className="text-xs text-warning">
          {t("Ayarlar › Gruplar'da olmayan grup: {{names}}. Grup açılana kadar kimseyi kapsamaz.", {
            names: unknown.join(", "),
          })}
        </p>
      )}
      {message && (
        <p id={`${id}-error`} role="alert" className="text-xs text-destructive">
          {t(message)}
        </p>
      )}
    </div>
  )
}
