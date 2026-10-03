import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { formatDate, formatNumber, formatSpend } from "@/lib/format"
import type { ApiKey } from "../types"
import { DeleteKeyButton } from "./delete-key-dialog"
import { KeyStatus } from "./key-status"

/** Sunum: liste prop olarak gelir. Silme yalnızca sahip/yönetici için (backend de denetler). */
export function KeysTable({ keys, canManage }: { keys: ApiKey[]; canManage: boolean }) {
  return (
    <>
      <KeysList keys={keys} canManage={canManage} />
      <div className="hidden rounded-lg border bg-card md:block">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Ad</TableHead>
              <TableHead>Anahtar</TableHead>
              <TableHead className="text-right">Harcama</TableHead>
              <TableHead className="text-right">Bütçe</TableHead>
              <TableHead className="text-right">Hız sınırı</TableHead>
              <TableHead>Durum</TableHead>
              <TableHead>Oluşturma</TableHead>
              {canManage && (
                <TableHead>
                  <span className="sr-only">İşlemler</span>
                </TableHead>
              )}
            </TableRow>
          </TableHeader>
          <TableBody>
            {keys.map((k) => (
              <TableRow key={k.id}>
                <TableCell className="max-w-56 truncate">{k.name}</TableCell>
                <TableCell className="font-mono text-[13px] text-muted-foreground" translate="no">
                  {k.masked}
                </TableCell>
                <TableCell className="text-right tabular-nums">{formatSpend(k.spend)}</TableCell>
                <TableCell className="text-right tabular-nums">
                  {k.max_budget == null ? (
                    <span className="text-muted-foreground">Sınırsız</span>
                  ) : (
                    formatSpend(k.max_budget)
                  )}
                </TableCell>
                <TableCell className="text-right tabular-nums">
                  {k.rpm_limit == null ? (
                    <span className="text-muted-foreground">Sınırsız</span>
                  ) : (
                    `${formatNumber(k.rpm_limit)} / dk`
                  )}
                </TableCell>
                <TableCell>
                  <KeyStatus status={k.status} />
                </TableCell>
                <TableCell className="text-muted-foreground">{formatDate(k.created_at)}</TableCell>
                {canManage && (
                  <TableCell className="text-right">
                    <DeleteKeyButton apiKey={k} />
                  </TableCell>
                )}
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </div>
    </>
  )
}

/** Dar ekran (< md): kart listesi; silme butonu görünür kalır. */
function KeysList({ keys, canManage }: { keys: ApiKey[]; canManage: boolean }) {
  return (
    <ul className="flex flex-col divide-y rounded-lg border bg-card md:hidden">
      {keys.map((k) => (
        <li key={k.id} className="flex flex-col gap-2 p-4">
          <div className="flex items-center justify-between gap-2">
            <span className="min-w-0 truncate">{k.name}</span>
            <KeyStatus status={k.status} />
          </div>
          <span className="font-mono text-[13px] text-muted-foreground" translate="no">
            {k.masked}
          </span>
          <dl className="grid grid-cols-3 gap-2 text-[13px]">
            <div>
              <dt className="text-xs text-muted-foreground">Harcama</dt>
              <dd className="tabular-nums">{formatSpend(k.spend)}</dd>
            </div>
            <div>
              <dt className="text-xs text-muted-foreground">Bütçe</dt>
              <dd className="tabular-nums">{k.max_budget == null ? "Sınırsız" : formatSpend(k.max_budget)}</dd>
            </div>
            <div>
              <dt className="text-xs text-muted-foreground">Hız sınırı</dt>
              <dd className="tabular-nums">{k.rpm_limit == null ? "Sınırsız" : `${formatNumber(k.rpm_limit)} / dk`}</dd>
            </div>
          </dl>
          <div className="flex items-center justify-between gap-2 text-xs text-muted-foreground">
            <span>Oluşturma: {formatDate(k.created_at)}</span>
            {canManage && <DeleteKeyButton apiKey={k} />}
          </div>
        </li>
      ))}
    </ul>
  )
}
