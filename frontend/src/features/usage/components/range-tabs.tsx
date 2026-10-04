import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { RANGES, type RangeKey } from "../range"

export function RangeTabs({ value, onChange }: { value: RangeKey; onChange: (v: RangeKey) => void }) {
  return (
    <Tabs value={value} onValueChange={(v) => onChange(v as RangeKey)}>
      <TabsList aria-label="Dönem">
        {RANGES.map((r) => (
          <TabsTrigger key={r.key} value={r.key}>
            {r.label}
          </TabsTrigger>
        ))}
      </TabsList>
    </Tabs>
  )
}
