import { useTranslation } from "react-i18next"

import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { RANGES, type RangeKey } from "../range"

export function RangeTabs({ value, onChange }: { value: RangeKey; onChange: (v: RangeKey) => void }) {
  const { t } = useTranslation()
  return (
    <Tabs
      value={value}
      onValueChange={(v) => {
        const next = RANGES.find((r) => r.key === v)
        if (next) onChange(next.key)
      }}
    >
      <TabsList aria-label={t("Dönem")}>
        {RANGES.map((r) => (
          <TabsTrigger key={r.key} value={r.key}>
            {t(r.label)}
          </TabsTrigger>
        ))}
      </TabsList>
    </Tabs>
  )
}
