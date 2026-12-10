/** İçerik kategorileri ızgarası: kullanıcı mesajı ve asistan cevabı için ayrı eylem; tabandaki kural kilitli. */
import { useTranslation } from "react-i18next"

import { categoryValues, ruleActionValues, sideValues } from "@/lib/api-types.gen"
import { CATEGORY } from "@/lib/guard-categories"
import { RULE_ACTION, SIDE } from "../../labels"
import { SIDE_KEY, categoryAction, ruleAtLeast, strongerRule } from "../../rules"
import type { Category, GuardRules, RuleAction, Side } from "../../types"
import { ChoiceSelect } from "./choice-select"
import { FloorLock } from "./floor-lock"

/** Kategoride Yönlendir yok: yönlendirme yalnızca kurumun yazdığı konularda (KYR). Küme `string` ki değer üretilen
 * tipte henüz yokken de derlensin. */
const TOPIC_ONLY: ReadonlySet<string> = new Set(["redirect"])
const CATEGORY_ACTIONS = ruleActionValues.filter((a) => !TOPIC_ONLY.has(a))

export function CategoryGrid({
  value,
  floor,
  onChange,
  disabled,
}: {
  value: GuardRules
  /** Profil düzenlerken kurum tabanı; tabanın kendisini düzenlerken yok */
  floor?: GuardRules
  onChange: (next: GuardRules) => void
  disabled?: boolean
}) {
  const { t } = useTranslation()
  const set = (side: Side, category: Category, action: RuleAction) =>
    onChange({ ...value, [SIDE_KEY[side]]: { ...value[SIDE_KEY[side]], [category]: action } })
  return (
    <section aria-labelledby="guard-categories" className="flex flex-col gap-3">
      <div>
        <h3 id="guard-categories" className="text-base font-semibold">
          {t("İçerik kategorileri")}
        </h3>
        <p className="text-sm text-muted-foreground">
          {t("Koruma modeli metnin anlamına bakar. İşaretlenen sayılır, engellenen kullanıcıya gösterilmez.")}
        </p>
      </div>
      <div className="flex flex-col divide-y rounded-lg border bg-card" role="table" aria-labelledby="guard-categories">
        <div role="row" className="hidden grid-cols-[minmax(0,1fr)_10rem_10rem] gap-4 px-4 py-2 sm:grid">
          <span role="columnheader" className="text-xs font-medium text-muted-foreground">
            {t("Kategori")}
          </span>
          {sideValues.map((side) => (
            <span key={side} role="columnheader" className="text-xs font-medium text-muted-foreground">
              {t(SIDE[side])}
            </span>
          ))}
        </div>
        {categoryValues.map((category) => (
          <div
            key={category}
            role="row"
            className="grid gap-2 px-4 py-3 sm:grid-cols-[minmax(0,1fr)_10rem_10rem] sm:items-center sm:gap-4"
          >
            <span role="rowheader" className="text-sm font-medium">
              {t(CATEGORY[category])}
            </span>
            {sideValues.map((side) => {
              const min = categoryAction(floor, side, category)
              const locked = min !== "off"
              const name = t("{{category}}, {{side}}", { category: t(CATEGORY[category]), side: t(SIDE[side]) })
              return (
                <div key={side} role="cell" className="flex flex-wrap items-center gap-2">
                  <span className="w-28 text-xs text-muted-foreground sm:hidden">{t(SIDE[side])}</span>
                  <ChoiceSelect
                    value={strongerRule(categoryAction(value, side, category), min)}
                    options={CATEGORY_ACTIONS}
                    labels={RULE_ACTION}
                    label={name}
                    disabled={disabled}
                    below={(o) => !ruleAtLeast(o, min)}
                    onChange={(a) => set(side, category, a)}
                  />
                  {locked && <FloorLock />}
                </div>
              )
            })}
          </div>
        ))}
      </div>
    </section>
  )
}
