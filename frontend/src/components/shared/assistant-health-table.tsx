/** Asistan karşılaştırma tablosu (TanStack Table v9; DZ5 adım 10). */
import { useState } from "react"
import { ArrowDownIcon, ArrowUpDownIcon, ArrowUpIcon } from "lucide-react"
import { cn } from "cn"
import { useTranslation } from "react-i18next"
import {
  type Row,
  type SortingState,
  createSortedRowModel,
  rowSortingFeature,
  sortFn_basic,
  tableFeatures,
  useTable,
} from "@tanstack/react-table"

import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { compareText, formatCompact } from "@/lib/format"
import { k } from "@/lib/i18n"
import {
  type AssistantHealth,
  Categories,
  ContextCell,
  SatisfactionCell,
  percent,
  seconds,
} from "./assistant-health-parts"

type SortKey = "name" | "runs" | "avg_ms" | "p95_ms" | "context" | "not_found" | "errors" | "satisfaction"

/** Sıralama değeri: oranlar çağrıya göre; memnuniyeti olmayan (geri bildirim yok) en sona. */
function sortValue(r: AssistantHealth, key: SortKey): number | string {
  switch (key) {
    case "name":
      return r.name
    case "context":
      return r.avg_context_tokens
    case "not_found":
      return r.runs ? r.not_found / r.runs : 0
    case "errors":
      return r.runs ? r.errors / r.runs : 0
    case "satisfaction":
      return r.liked + r.disliked ? r.liked / (r.liked + r.disliked) : -1
    default:
      return r[key]
  }
}

const COLUMNS: { key: SortKey; label: string; numeric: boolean }[] = [
  { key: "name", label: k("Asistan"), numeric: false },
  { key: "runs", label: k("Çağrı"), numeric: true },
  { key: "avg_ms", label: k("Ortalama süre"), numeric: true },
  { key: "p95_ms", label: k("En yavaş %5"), numeric: true },
  { key: "context", label: k("Ort. bağlam"), numeric: true },
  { key: "not_found", label: k("Bulamadım"), numeric: true },
  { key: "errors", label: k("Hata"), numeric: true },
  { key: "satisfaction", label: k("Memnuniyet"), numeric: true },
]

/** TanStack Table (v9 `useTable`): sıralama özelliği ve sıralı satır modeli; metin seçili dilde (`compareText`). */
const features = tableFeatures({ rowSortingFeature, sortedRowModel: createSortedRowModel() })
const byName = (a: Row<typeof features, AssistantHealth>, b: Row<typeof features, AssistantHealth>) =>
  compareText(a.original.name, b.original.name)
const columns = COLUMNS.map((c) => ({
  id: c.key,
  accessorFn: (r: AssistantHealth) => sortValue(r, c.key),
  sortFn: c.numeric ? sortFn_basic : byName,
  sortDescFirst: c.numeric,
}))
const INITIAL_SORTING: SortingState = [{ id: "runs", desc: true }]

/** Asistan karşılaştırma tablosu: başlığa tıklayınca o sütuna göre sıralanır (tekrar tıkla: ters). */
export function AssistantHealthTable({ rows }: { rows: AssistantHealth[] }) {
  const { t } = useTranslation()
  const [sorting, setSorting] = useState<SortingState>(INITIAL_SORTING)
  const table = useTable({
    features,
    columns,
    data: rows,
    getRowId: (r) => r.slug,
    state: { sorting },
    onSortingChange: setSorting,
    enableSortingRemoval: false,
    enableMultiSort: false,
  })
  const sorted = table.getRowModel().rows.map((row) => row.original)
  return (
    <div className="hidden overflow-x-auto rounded-xl border bg-card shadow-xs md:block">
      <Table>
        <TableHeader>
          <TableRow>
            {COLUMNS.map((c) => {
              const column = table.getColumn(c.key)
              const dir = column?.getIsSorted() ?? false
              const active = dir !== false
              const Icon = !active ? ArrowUpDownIcon : dir === "desc" ? ArrowDownIcon : ArrowUpIcon
              return (
                <TableHead
                  key={c.key}
                  className={c.numeric ? "text-right" : undefined}
                  aria-sort={!active ? "none" : dir === "desc" ? "descending" : "ascending"}
                >
                  <button
                    type="button"
                    onClick={column?.getToggleSortingHandler()}
                    className={cn(
                      "inline-flex items-center gap-1 rounded-sm outline-none hover:text-foreground focus-visible:ring-3 focus-visible:ring-ring/50",
                      c.numeric && "flex-row-reverse",
                      active && "text-foreground"
                    )}
                  >
                    {t(c.label)}
                    <Icon aria-hidden className={cn("size-3.5", !active && "opacity-40")} />
                  </button>
                </TableHead>
              )
            })}
            <TableHead>{t("Hata türleri")}</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {sorted.map((r) => (
            <TableRow key={r.slug}>
              <TableCell className="max-w-56 truncate font-medium">{r.name}</TableCell>
              <TableCell className="text-right tabular-nums">{formatCompact(r.runs)}</TableCell>
              <TableCell className="text-right tabular-nums">{seconds(r.avg_ms)}</TableCell>
              <TableCell className="text-right tabular-nums">{seconds(r.p95_ms)}</TableCell>
              <TableCell className="text-right tabular-nums">
                <ContextCell row={r} />
              </TableCell>
              <TableCell className="text-right tabular-nums">{percent(r.not_found, r.runs)}</TableCell>
              <TableCell className="text-right tabular-nums">{percent(r.errors, r.runs)}</TableCell>
              <TableCell
                className="text-right tabular-nums"
                title={t("{{up}} beğeni, {{down}} beğenmeme", { up: r.liked, down: r.disliked })}
              >
                <SatisfactionCell row={r} />
              </TableCell>
              <TableCell>
                <Categories row={r} />
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
      <p className="border-t px-4 py-3 text-label text-muted-foreground">
        {t(
          "Bulamadım: asistan dokümanlarda dayanak bulamadı. Oran yüksekse bu konularda doküman eksik olabilir; ilgili dokümanı yükleyip asistana bağla."
        )}
      </p>
    </div>
  )
}
