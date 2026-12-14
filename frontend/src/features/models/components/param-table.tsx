import { useTranslation } from "react-i18next"

import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import type { ParamRow } from "@/lib/models/services"

/** Ayarlanabilen parametreler: sohbette aralık ve öneri modelin şemasından; ses parametrelerinde yalnızca açıklama.
 * Açıklama adın altında: dar ekranda sütunlar yatay kaymadan sığar. */
export function ParamTable({ rows }: { rows: ParamRow[] }) {
  const { t } = useTranslation()
  const ranged = rows.some((r) => r.range)
  return (
    <div className="rounded-md border">
      <Table className="text-label">
        <TableHeader>
          <TableRow>
            <TableHead>{t("Parametre")}</TableHead>
            {ranged && <TableHead>{t("Aralık")}</TableHead>}
            {ranged && <TableHead>{t("Önerilen")}</TableHead>}
          </TableRow>
        </TableHeader>
        <TableBody>
          {rows.map((r) => (
            <TableRow key={r.name} className="align-top">
              <TableCell className="whitespace-normal">
                <div className="flex flex-wrap items-baseline gap-x-2">
                  {r.label && <span className="font-medium">{r.label}</span>}
                  <span className="font-mono text-xs text-muted-foreground" translate="no">
                    {r.name}
                  </span>
                </div>
                <p className="mt-0.5 text-xs text-muted-foreground">{r.help}</p>
              </TableCell>
              {ranged && <TableCell className="tabular-nums">{r.range}</TableCell>}
              {ranged && <TableCell className="font-medium tabular-nums">{r.recommended}</TableCell>}
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  )
}
