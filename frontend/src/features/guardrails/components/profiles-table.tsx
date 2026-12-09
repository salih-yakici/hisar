/** Profil listesi (TanStack Table v9): ad, kip rozeti, varsayılan, kullanan asistan; dar ekranda kart. */
import { useState } from "react"
import { ArrowDownIcon, ArrowUpDownIcon, ArrowUpIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { cn } from "cn"
import {
  type Row,
  type SortingState,
  createSortedRowModel,
  rowSortingFeature,
  sortFn_basic,
  tableFeatures,
  useTable,
} from "@tanstack/react-table"

import { StatusBadge } from "@/components/shared/status-badge"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { compareText, formatNumber } from "@/lib/format"
import { k } from "@/lib/i18n"
import { MODE } from "../labels"
import { sameAsDefaultLabel } from "../rules"
import type { GuardProfile } from "../types"
import { ProfileActions } from "./profile-actions"

type SortKey = "name" | "mode" | "usage"
const COLUMNS: { key: SortKey; label: string; numeric: boolean }[] = [
  { key: "name", label: k("Profil"), numeric: false },
  { key: "mode", label: k("Kip"), numeric: false },
  { key: "usage", label: k("Kullanan asistan"), numeric: true },
]

const features = tableFeatures({ rowSortingFeature, sortedRowModel: createSortedRowModel() })
type ProfileRow = GuardProfile & { usage: number | null }
const byName = (a: Row<typeof features, ProfileRow>, b: Row<typeof features, ProfileRow>) =>
  compareText(a.original.name, b.original.name)
const columns = COLUMNS.map((c) => ({
  id: c.key,
  accessorFn: (r: ProfileRow) => (c.key === "name" ? r.name : c.key === "mode" ? r.policy.mode : (r.usage ?? -1)),
  sortFn: c.key === "name" ? byName : sortFn_basic,
  sortDescFirst: c.numeric,
}))
const INITIAL_SORTING: SortingState = [{ id: "name", desc: false }]

export function ProfilesTable({
  profiles,
  usage,
  canManage,
  onEdit,
}: {
  profiles: GuardProfile[]
  /** Profil kimliği → kullanan asistan sayısı; asistan listesi görülemiyorsa yok */
  usage?: Record<string, number>
  canManage: boolean
  onEdit: (id: string) => void
}) {
  const { t } = useTranslation()
  const [sorting, setSorting] = useState<SortingState>(INITIAL_SORTING)
  const data: ProfileRow[] = profiles.map((p) => ({ ...p, usage: usage ? (usage[p.id] ?? 0) : null }))
  const table = useTable<typeof features, ProfileRow>({
    features,
    columns,
    data,
    getRowId: (r) => r.id,
    state: { sorting },
    onSortingChange: setSorting,
    enableSortingRemoval: false,
    enableMultiSort: false,
  })
  const rows = table.getRowModel().rows.map((r) => r.original)
  const usageText = (n: number | null) => (n === null ? "—" : formatNumber(n))
  return (
    <>
      <div className="hidden rounded-xl border bg-card shadow-xs md:block">
        <Table aria-label={t("Koruma profilleri")}>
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
                        "inline-flex min-h-6 items-center gap-1 rounded-sm outline-none hover:text-foreground focus-visible:ring-3 focus-visible:ring-ring/50",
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
              <TableHead>
                <span className="sr-only">{t("İşlemler")}</span>
              </TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {rows.map((p) => (
              <TableRow key={p.id}>
                <TableCell className="max-w-80">
                  <span className="flex min-w-0 items-center gap-2">
                    <span className="truncate font-medium" title={p.name}>
                      {p.name}
                    </span>
                    {p.is_default && !sameAsDefaultLabel(p.name, t("Kurum varsayılanı")) && (
                      <StatusBadge tone="neutral">{t("Kurum varsayılanı")}</StatusBadge>
                    )}
                  </span>
                </TableCell>
                <TableCell>
                  <StatusBadge tone={MODE[p.policy.mode].tone}>{t(MODE[p.policy.mode].label)}</StatusBadge>
                </TableCell>
                <TableCell className="text-right tabular-nums">{usageText(p.usage)}</TableCell>
                <TableCell className="text-right">
                  <ProfileActions profile={p} canManage={canManage} onEdit={onEdit} />
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </div>
      <ul className="flex flex-col gap-3 md:hidden" aria-label={t("Koruma profilleri")}>
        {rows.map((p) => (
          <li key={p.id} className="flex flex-col gap-3 rounded-lg border bg-card p-4">
            <div className="flex flex-wrap items-center gap-2">
              <span className="min-w-0 font-medium break-words">{p.name}</span>
              <StatusBadge tone={MODE[p.policy.mode].tone}>{t(MODE[p.policy.mode].label)}</StatusBadge>
              {p.is_default && !sameAsDefaultLabel(p.name, t("Kurum varsayılanı")) && (
                <StatusBadge tone="neutral">{t("Kurum varsayılanı")}</StatusBadge>
              )}
            </div>
            <p className="text-sm text-muted-foreground">
              {t("Kullanan asistan: {{count}}", { count: usageText(p.usage) })}
            </p>
            <ProfileActions profile={p} canManage={canManage} onEdit={onEdit} />
          </li>
        ))}
      </ul>
    </>
  )
}
