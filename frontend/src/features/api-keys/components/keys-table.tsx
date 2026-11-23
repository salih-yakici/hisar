import { useTranslation } from "react-i18next"

import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { formatDate, formatNumber } from "@/lib/format"
import type { ApiKey } from "../types"
import { DeleteKeyButton } from "@/features/api-keys/components/delete-key-button"
import { KeyStatus } from "./key-status"
import { useFormatSpend } from "@/lib/currency-provider"

/** Sunum: liste prop olarak gelir. Silme yalnızca sahip/yönetici için (backend de denetler). */
export function KeysTable({ keys, canManage }: { keys: ApiKey[]; canManage: boolean }) {
  const { t } = useTranslation()
  const formatSpend = useFormatSpend()
  return (
    <>
      <KeysList keys={keys} canManage={canManage} />
      <div className="hidden rounded-lg border bg-card md:block">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>{t("Ad")}</TableHead>
              <TableHead>{t("Anahtar")}</TableHead>
              <TableHead className="text-right">{t("Harcama")}</TableHead>
              <TableHead className="text-right">{t("Bütçe")}</TableHead>
              <TableHead className="text-right">{t("Hız sınırı")}</TableHead>
              <TableHead>{t("Durum")}</TableHead>
              <TableHead>{t("Oluşturma")}</TableHead>
              {canManage && (
                <TableHead>
                  <span className="sr-only">{t("İşlemler")}</span>
                </TableHead>
              )}
            </TableRow>
          </TableHeader>
          <TableBody>
            {keys.map((k) => (
              <TableRow key={k.id}>
                <TableCell className="max-w-56 truncate">{k.name}</TableCell>
                <TableCell className="font-mono text-label text-muted-foreground" translate="no">
                  {k.masked}
                </TableCell>
                <TableCell className="text-right tabular-nums">{formatSpend(k.spend)}</TableCell>
                <TableCell className="text-right tabular-nums">
                  {k.max_budget == null ? (
                    <span className="text-muted-foreground">{t("Sınırsız")}</span>
                  ) : (
                    formatSpend(k.max_budget)
                  )}
                </TableCell>
                <TableCell className="text-right tabular-nums">
                  {k.rpm_limit == null ? (
                    <span className="text-muted-foreground">{t("Sınırsız")}</span>
                  ) : (
                    t("{{n}} / dk", { n: formatNumber(k.rpm_limit) })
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
  const { t } = useTranslation()
  const formatSpend = useFormatSpend()
  return (
    <ul className="flex flex-col divide-y rounded-lg border bg-card md:hidden">
      {keys.map((k) => (
        <li key={k.id} className="flex flex-col gap-2 p-4">
          <div className="flex items-center justify-between gap-2">
            <span className="min-w-0 truncate">{k.name}</span>
            <KeyStatus status={k.status} />
          </div>
          <span className="font-mono text-label text-muted-foreground" translate="no">
            {k.masked}
          </span>
          <dl className="grid grid-cols-3 gap-2 text-label">
            <div>
              <dt className="text-xs text-muted-foreground">{t("Harcama")}</dt>
              <dd className="tabular-nums">{formatSpend(k.spend)}</dd>
            </div>
            <div>
              <dt className="text-xs text-muted-foreground">{t("Bütçe")}</dt>
              <dd className="tabular-nums">{k.max_budget == null ? t("Sınırsız") : formatSpend(k.max_budget)}</dd>
            </div>
            <div>
              <dt className="text-xs text-muted-foreground">{t("Hız sınırı")}</dt>
              <dd className="tabular-nums">
                {k.rpm_limit == null ? t("Sınırsız") : t("{{n}} / dk", { n: formatNumber(k.rpm_limit) })}
              </dd>
            </div>
          </dl>
          <div className="flex items-center justify-between gap-2 text-xs text-muted-foreground">
            <span>{t("Oluşturma: {{date}}", { date: formatDate(k.created_at) })}</span>
            {canManage && <DeleteKeyButton apiKey={k} />}
          </div>
        </li>
      ))}
    </ul>
  )
}
