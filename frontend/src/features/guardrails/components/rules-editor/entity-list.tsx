/** Kişisel veriler (KVKK paketi): varlık başına kapalı / maskele / engelle; tabandaki varlık kilitli. */
import { useTranslation } from "react-i18next"

import { entityActionValues } from "@/lib/api-types.gen"
import { k } from "@/lib/i18n"
import { ENTITY_ACTION } from "../../labels"
import { entityAtLeast, entityRule, floorEntity } from "../../rules"
import type { EntityAction, GuardPackEntity, GuardRules } from "../../types"
import { ChoiceSelect } from "./choice-select"
import { FloorLock } from "./floor-lock"

type Choice = "off" | EntityAction
const CHOICES: readonly Choice[] = ["off", ...entityActionValues]
const LABELS: Record<Choice, string> = { off: k("Kapalı"), ...ENTITY_ACTION }

export function EntityList({
  pack,
  packName,
  value,
  floor,
  onChange,
  disabled,
}: {
  pack: GuardPackEntity[]
  packName: string
  value: GuardRules
  floor?: GuardRules
  onChange: (next: GuardRules) => void
  disabled?: boolean
}) {
  const { t } = useTranslation()
  const set = (slug: string, choice: Choice) =>
    onChange({
      ...value,
      entities: {
        ...value.entities,
        [slug]: choice === "off" ? { enabled: false, action: "mask" } : { enabled: true, action: choice },
      },
    })
  return (
    <section aria-labelledby="guard-entities" className="flex flex-col gap-3">
      <div>
        <h3 id="guard-entities" className="text-base font-semibold">
          {t("Kişisel veriler (KVKK)")}
        </h3>
        <p className="text-sm text-muted-foreground">
          {t("{{pack}}: kişisel veriler modele ulaşmadan maskelenir ya da istek engellenir.", { pack: packName })}
        </p>
      </div>
      <ul className="grid gap-3 sm:grid-cols-2">
        {pack.map((e) => {
          const rule = entityRule(value, e)
          const min = floorEntity(floor, e.slug)
          const own: Choice = rule.enabled ? rule.action : "off"
          const shown: Choice = min && (own === "off" || !entityAtLeast(own, min)) ? min : own
          return (
            <li key={e.slug} className="flex items-start justify-between gap-3 rounded-lg border bg-card p-4">
              <div className="flex min-w-0 flex-col gap-1">
                <span className="text-sm font-medium">{e.name}</span>
                <span className="text-xs text-muted-foreground">{e.description}</span>
                <span className="flex flex-wrap items-center gap-2">
                  <code
                    className="rounded-sm bg-secondary px-1.5 py-0.5 font-mono text-xs text-muted-foreground"
                    translate="no"
                  >
                    [{e.label}_REDACTED]
                  </code>
                  {min && <FloorLock />}
                </span>
              </div>
              <ChoiceSelect
                value={shown}
                options={CHOICES}
                labels={LABELS}
                label={t("{{name}} eylemi", { name: e.name })}
                disabled={disabled}
                below={(o) => min !== null && (o === "off" || !entityAtLeast(o, min))}
                onChange={(c) => set(e.slug, c)}
              />
            </li>
          )
        })}
      </ul>
    </section>
  )
}
