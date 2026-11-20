import { useId, useState } from "react"
import { SearchIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { Input } from "@/components/ui/input"
import { translate } from "@/lib/i18n"
import { groupByModule, moduleLabel, moduleOf, permissionLabel } from "@/lib/permission-labels"
import { matches } from "@/lib/text-search"
import { canToggle } from "../rules"
import type { PermissionInfo } from "../types"

/**
 * Modüle göre gruplu, aranabilir izin onay kutuları (YT2 §4). Kişinin kendi etkin izninde olmayan izin devre dışı ve
 * gerekçeli (K4: koyamaz da çıkaramaz da); salt okunurda hepsi devre dışı, gerekçe yok. Arama iki dilde (Türkçe metin
 * ve çevirisi, izin adı), Türkçe harf duyarsız.
 */
export function PermissionPicker({
  catalog,
  value,
  onChange,
  actorPerms,
  readOnly = false,
  invalid = false,
  describedBy,
}: {
  catalog: PermissionInfo[]
  value: string[]
  onChange: (next: string[]) => void
  actorPerms: readonly string[]
  readOnly?: boolean
  invalid?: boolean
  describedBy?: string
}) {
  const { t } = useTranslation()
  const id = useId()
  const [query, setQuery] = useState("")
  const chosen = new Set(value)
  const shown = catalog.filter((p) => {
    const label = permissionLabel(p.name, p.description)
    return matches(query, label, translate(label), p.name, moduleLabel(moduleOf(p.name)))
  })
  const groups = groupByModule(shown, (p) => p.module || moduleOf(p.name))
  const toggle = (name: string, on: boolean) => onChange(on ? [...value, name].sort() : value.filter((v) => v !== name))

  return (
    <div className="flex flex-col gap-3">
      <div className="relative">
        <SearchIcon
          aria-hidden
          className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground"
        />
        <Input
          type="search"
          aria-label={t("İzinlerde ara")}
          placeholder={t("İzinlerde ara (ör. anahtar, görev, ses)")}
          value={query}
          maxLength={100}
          onChange={(e) => setQuery(e.target.value)}
          className="pl-9"
        />
      </div>
      <p className="text-xs text-muted-foreground tabular-nums" aria-live="polite">
        {t("{{n}} / {{total}} izin seçili", { n: value.length, total: catalog.length })}
      </p>
      {groups.length === 0 && (
        <p className="text-sm text-muted-foreground">
          {t("“{{query}}” ile eşleşen izin yok. Başka bir sözcük dene.", { query })}
        </p>
      )}
      <div
        className="flex flex-col gap-4"
        aria-invalid={invalid || undefined}
        aria-describedby={describedBy}
        role="group"
        aria-label={t("İzinler")}
      >
        {groups.map(([module, items]) => {
          const count = items.filter((p) => chosen.has(p.name)).length
          return (
            <fieldset key={module} className="flex flex-col rounded-lg border">
              <legend className="sr-only">{t(moduleLabel(module))}</legend>
              <div aria-hidden className="flex items-center justify-between gap-2 border-b bg-muted/40 px-3 py-2">
                <span className="text-sm font-medium">{t(moduleLabel(module))}</span>
                <span className="text-xs text-muted-foreground tabular-nums">
                  {count} / {items.length}
                </span>
              </div>
              <ul className="flex flex-col divide-y">
                {items.map((p) => {
                  const held = canToggle(actorPerms, p.name)
                  const disabled = readOnly || !held
                  const reasonId = `${id}-${p.name}-reason`
                  return (
                    <li key={p.name}>
                      <label
                        htmlFor={`${id}-${p.name}`}
                        className="flex min-h-11 cursor-pointer items-start gap-3 px-3 py-2 has-[:disabled]:cursor-not-allowed"
                      >
                        <input
                          id={`${id}-${p.name}`}
                          type="checkbox"
                          className="mt-0.5 size-4 shrink-0 accent-[var(--primary)]"
                          checked={chosen.has(p.name)}
                          disabled={disabled}
                          aria-describedby={!readOnly && !held ? reasonId : undefined}
                          onChange={(e) => toggle(p.name, e.target.checked)}
                        />
                        <span className="flex min-w-0 flex-1 flex-col gap-0.5">
                          <span className={disabled ? "text-sm text-muted-foreground" : "text-sm"}>
                            {t(permissionLabel(p.name, p.description))}
                          </span>
                          <span className="font-mono text-xs break-all text-muted-foreground" translate="no">
                            {p.name}
                          </span>
                          {!readOnly && !held && (
                            <span id={reasonId} className="text-xs text-muted-foreground">
                              {t("Bu izin sende yok; role koyamaz ya da rolden çıkaramazsın.")}
                            </span>
                          )}
                        </span>
                      </label>
                    </li>
                  )
                })}
              </ul>
            </fieldset>
          )
        })}
      </div>
    </div>
  )
}
