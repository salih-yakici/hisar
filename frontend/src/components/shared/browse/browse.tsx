/**
 * Göz atma düzeni (Skill'ler, Katalog; ileride MCP kataloğu): arama, veriden üretilen süzgeç çipleri, sıralama, kart
 * ızgarası ve "daha fazla göster". Süzme ve sıralama çağıranda (durum adreste); bu bileşen yalnızca yerleşim. Arama,
 * süzgeç ve sıralama verilmezse araç çubuğu çizilmez (az kartlı katalog).
 */
import { useState } from "react"
import type { ReactNode } from "react"
import { SearchIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { cn } from "cn"

import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"

export interface BrowseOption {
  value: string
  label: string
  count?: number
}

interface BrowseFilter {
  id: string
  label: string
  options: BrowseOption[]
  value: string
  onChange: (value: string) => void
}

const PAGE = 24

export function Browse<T>({
  items,
  keyOf,
  renderCard,
  search,
  filters = [],
  sort,
  lead,
  trail,
  trailWide = false,
  empty,
  onClear,
  label,
}: {
  items: T[]
  keyOf: (item: T) => string
  renderCard: (item: T) => ReactNode
  search?: { value: string; onChange: (value: string) => void; placeholder: string; label: string }
  filters?: BrowseFilter[]
  sort?: { value: string; onChange: (value: string) => void; options: BrowseOption[] }
  /** Izgaranın ilk hücresi (ör. "Kendi skill'ini yaz" kartı) */
  lead?: ReactNode
  /** Izgaranın son hücresi (ör. "Yakında" kartı); sonuç boşken çizilmez */
  trail?: ReactNode
  /** Son hücre geniş ekranda iki sütun kaplar (tek kartın yanında) */
  trailWide?: boolean
  /** Sonuç boşken açıklama (süzgeci temizle düğmesi ayrıca) */
  empty: string
  onClear: () => void
  label: string
}) {
  const { t } = useTranslation()
  const [limit, setLimit] = useState(PAGE)
  const filtered = (search?.value.trim() ?? "") !== "" || filters.some((f) => f.value !== f.options[0]?.value)
  const toolbar = search !== undefined || filters.length > 0 || sort !== undefined
  return (
    <div className="flex flex-col gap-4">
      {toolbar && (
        <div className="flex flex-col gap-3 rounded-xl border bg-card p-3 shadow-xs">
          {(search || sort) && (
            <div className="flex flex-wrap items-center gap-3">
              {search && (
                <div className="relative min-w-56 flex-1">
                  <SearchIcon
                    aria-hidden
                    className="pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-muted-foreground"
                  />
                  <Input
                    type="search"
                    aria-label={search.label}
                    placeholder={search.placeholder}
                    className="pl-8"
                    maxLength={100}
                    value={search.value}
                    onChange={(e) => {
                      search.onChange(e.target.value)
                      setLimit(PAGE)
                    }}
                  />
                </div>
              )}
              {sort && (
                <NativeSelect
                  aria-label={t("Sırala")}
                  className="w-auto"
                  value={sort.value}
                  onChange={(e) => sort.onChange(e.target.value)}
                >
                  {sort.options.map((o) => (
                    <NativeSelectOption key={o.value} value={o.value}>
                      {o.label}
                    </NativeSelectOption>
                  ))}
                </NativeSelect>
              )}
            </div>
          )}
          {filters.map((f) =>
            f.options.length > 2 ? (
              <div key={f.id} role="radiogroup" aria-label={f.label} className="flex flex-wrap items-center gap-1.5">
                <span className="mr-1 text-xs text-muted-foreground">{f.label}</span>
                {f.options.map((o) => (
                  <button
                    key={o.value || "all"}
                    type="button"
                    role="radio"
                    aria-checked={f.value === o.value}
                    onClick={() => {
                      f.onChange(o.value)
                      setLimit(PAGE)
                    }}
                    className={cn(
                      "h-7 rounded-full border px-2.5 text-xs transition-[background-color,border-color,color] duration-150 outline-none focus-visible:ring-3 focus-visible:ring-ring/50",
                      f.value === o.value
                        ? "border-primary bg-primary/10 font-medium text-primary"
                        : "bg-card text-muted-foreground hover:text-foreground"
                    )}
                  >
                    {o.label}
                    {o.count != null && <span className="ml-1 tabular-nums opacity-70">{o.count}</span>}
                  </button>
                ))}
              </div>
            ) : null
          )}
        </div>
      )}
      {toolbar && (
        <p className="text-xs text-muted-foreground" aria-live="polite">
          {t("{{count}} sonuç", { count: items.length })}
        </p>
      )}
      {items.length === 0 && !lead ? (
        <div className="flex flex-col items-start gap-3 rounded-xl border border-dashed bg-card p-5 text-sm text-muted-foreground">
          <p>{empty}</p>
          {filtered && (
            <Button variant="outline" size="sm" onClick={onClear}>
              {t("Süzgeci temizle")}
            </Button>
          )}
        </div>
      ) : (
        <ul aria-label={label} className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {lead && <li className="flex">{lead}</li>}
          {items.slice(0, limit).map((item) => (
            <li key={keyOf(item)} className="flex">
              {renderCard(item)}
            </li>
          ))}
          {trail && items.length > 0 && <li className={cn("flex", trailWide && "xl:col-span-2")}>{trail}</li>}
        </ul>
      )}
      {items.length > limit && (
        <Button variant="outline" className="self-center" onClick={() => setLimit((n) => n + PAGE)}>
          {t("Daha fazla göster ({{count}})", { count: items.length - limit })}
        </Button>
      )}
    </div>
  )
}

/** Izgaradaki kart: tıklanınca önizleme açılır; içerik çağırandan. */
export function BrowseCard({
  onOpen,
  children,
  className,
}: {
  onOpen: () => void
  children: ReactNode
  className?: string
}) {
  return (
    <button
      type="button"
      onClick={onOpen}
      aria-haspopup="dialog"
      className={cn(
        "flex w-full flex-col gap-2 overflow-hidden rounded-xl border bg-card p-4 text-left shadow-xs transition-[background-color,border-color] duration-150 outline-none hover:border-primary/40 hover:bg-accent/30 focus-visible:ring-3 focus-visible:ring-ring/50",
        className
      )}
    >
      {children}
    </button>
  )
}

/** Değer listesinden süzgeç seçenekleri: "Tümü" önde, sayılarıyla, alfabetik. */
export function optionsOf(values: string[], allLabel: string): BrowseOption[] {
  const counts = new Map<string, number>()
  for (const v of values) if (v) counts.set(v, (counts.get(v) ?? 0) + 1)
  return [
    { value: "", label: allLabel, count: values.length },
    ...[...counts]
      .sort(([a], [b]) => a.localeCompare(b, "tr"))
      .map(([value, count]) => ({ value, label: value, count })),
  ]
}
