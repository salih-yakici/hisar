/** Kip seçimi: izle (yalnızca sayılır) ya da uygula; taban her kipte uygulanır. */
import { useTranslation } from "react-i18next"
import { cn } from "cn"

import { modeValues } from "@/lib/api-types.gen"
import { enumMap } from "@/lib/enum-map"
import { k } from "@/lib/i18n"
import { MODE } from "../labels"
import type { Mode } from "../types"

const HELP = enumMap(modeValues)<string>({
  monitor: k("Hiçbir şey engellenmez ya da maskelenmez; Etkinlik'te “uygulansaydı” olarak sayılır."),
  enforce: k("Kurallar uygulanır: engellenen istek modele gitmez, kişisel veri maskelenir."),
})

export function ModePicker({ value, onChange }: { value: Mode; onChange: (m: Mode) => void }) {
  const { t } = useTranslation()
  return (
    <fieldset className="flex flex-col gap-2">
      <legend className="mb-1 text-sm font-medium">{t("Kip")}</legend>
      <div className="grid gap-3 sm:grid-cols-2">
        {modeValues.map((m) => (
          <label
            key={m}
            className={cn(
              "flex cursor-pointer flex-col gap-1 rounded-lg border bg-card p-4 transition-[border-color,background-color] duration-150 has-focus-visible:ring-3 has-focus-visible:ring-ring/50",
              value === m && "border-primary/40 bg-primary/5"
            )}
          >
            <span className="flex items-center gap-2 text-sm font-medium">
              <input
                type="radio"
                name="profile-mode"
                value={m}
                checked={value === m}
                onChange={() => onChange(m)}
                className="size-4 accent-primary"
              />
              {t(MODE[m].label)}
            </span>
            <span className="text-xs text-muted-foreground">{t(HELP[m])}</span>
          </label>
        ))}
      </div>
      <p className="text-xs text-muted-foreground">{t("Taban kuralları her kipte uygulanır.")}</p>
    </fieldset>
  )
}
