import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { formatDate, formatNumber, formatSpend } from "@/lib/format"
import type { ApiKey } from "../types"
import { DeleteKeyButton } from "./delete-key-dialog"
import { KeyStatus } from "./key-status"

/** Sunum: liste prop olarak gelir. Silme yalnızca sahip/yönetici için (backend de denetler). */
export function KeysTable({ keys, canManage }: { keys: ApiKey[]; canManage: boolean }) {
  return (
    <div className="rounded-lg border bg-card">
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
                {k.max_budget == null ? <span className="text-muted-foreground">Sınırsız</span> : formatSpend(k.max_budget)}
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
  )
}
