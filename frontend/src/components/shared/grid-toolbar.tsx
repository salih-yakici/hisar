import { SearchIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { Input } from "@/components/ui/input"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"

/** Izgara araç çubuğu (ilk örnekteki üst bar): sayı, arama, sıralama. Durum ve çevrilmiş metinler çağıranda
 * (noun: count seçeneğiyle çevrilmiş ad — İngilizcede tekil/çoğul). */
export function GridToolbar<S extends string>({
  count,
  noun,
  query,
  onQuery,
  sort,
  onSort,
  sorts,
  searchLabel,
}: {
  count: number
  noun: string
  query: string
  onQuery: (q: string) => void
  sort: S
  onSort: (s: S) => void
  /** label: çeviri anahtarı (k ile işaretli) */
  sorts: readonly { value: S; label: string }[]
  searchLabel: string
}) {
  const { t } = useTranslation()
  return (
    <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
      <p className="text-sm text-muted-foreground tabular-nums" aria-live="polite">
        {count} {noun}
      </p>
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
        <div className="relative sm:w-72">
          <SearchIcon
            aria-hidden
            className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground"
          />
          <Input
            type="search"
            value={query}
            onChange={(e) => onQuery(e.target.value)}
            placeholder={searchLabel}
            aria-label={searchLabel}
            className="pl-9"
          />
        </div>
        <NativeSelect
          aria-label={t("Sıralama")}
          value={sort}
          onChange={(e) => {
            const next = sorts.find((s) => s.value === e.target.value)
            if (next) onSort(next.value)
          }}
          className="sm:w-48"
        >
          {sorts.map((s) => (
            <NativeSelectOption key={s.value} value={s.value}>
              {t(s.label)}
            </NativeSelectOption>
          ))}
        </NativeSelect>
      </div>
    </div>
  )
}

/** Türkçe duyarlı arama eşleşmesi (İ/ı katlaması). */
export function matches(query: string, ...fields: (string | null | undefined)[]): boolean {
  const q = query.trim().toLocaleLowerCase("tr")
  if (!q) return true
  return fields.some((f) => f?.toLocaleLowerCase("tr").includes(q))
}
