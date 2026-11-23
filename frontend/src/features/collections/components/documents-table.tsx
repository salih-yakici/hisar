import { useTranslation } from "react-i18next"

import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { formatBytes, formatDateTime, formatNumber } from "@/lib/format"
import type { DocumentItem } from "../types"
import { DeleteDocumentButton } from "@/features/collections/components/delete-document-button"
import { DocumentStatus } from "./document-status"
import { DocumentViewerButton } from "@/features/collections/components/document-viewer-button"
import { lookup } from "@/lib/lookup"

const TYPE_LABEL = {
  "application/pdf": "PDF",
  "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "DOCX",
  "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": "XLSX",
  "application/vnd.openxmlformats-officedocument.presentationml.presentation": "PPTX",
  "text/html": "HTML",
  "text/markdown": "MD",
  "text/plain": "TXT",
} as const

const typeLabel = (mime: string) => lookup(TYPE_LABEL, mime) ?? mime

/** docs/10: ad, tip, sayfa, durum, tarih. Dar ekranda kart listesi (işlem butonları görünür kalır). */
export function DocumentsTable({ documents, canManage }: { documents: DocumentItem[]; canManage: boolean }) {
  const { t } = useTranslation()
  return (
    <>
      <ul className="flex flex-col divide-y rounded-lg border bg-card md:hidden">
        {documents.map((d) => (
          <li key={d.id} className="flex flex-col gap-2 p-4">
            <div className="flex min-w-0 items-start justify-between gap-3">
              <span className="min-w-0">
                <DocumentViewerButton document={d} />
              </span>
              {canManage && <DeleteDocumentButton document={d} />}
            </div>
            <DocumentStatus document={d} />
            <span className="text-xs text-muted-foreground">
              {typeLabel(d.mime_type)} · {formatBytes(d.size_bytes)}
              {d.page_count != null &&
                ` · ${t("{{n}} sayfa", { n: formatNumber(d.page_count), count: d.page_count })}`}{" "}
              · {formatDateTime(d.updated_at)}
            </span>
          </li>
        ))}
      </ul>
      <div className="hidden rounded-lg border bg-card md:block">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>{t("Ad")}</TableHead>
              <TableHead>{t("Tür")}</TableHead>
              <TableHead className="text-right">{t("Boyut")}</TableHead>
              <TableHead className="text-right">{t("Sayfa")}</TableHead>
              <TableHead>{t("Durum")}</TableHead>
              <TableHead>{t("Güncelleme")}</TableHead>
              {canManage && (
                <TableHead>
                  <span className="sr-only">{t("İşlemler")}</span>
                </TableHead>
              )}
            </TableRow>
          </TableHeader>
          <TableBody>
            {documents.map((d) => (
              <TableRow key={d.id}>
                <TableCell className="max-w-72">
                  <DocumentViewerButton document={d} />
                  {d.version > 1 && (
                    <span className="block text-xs text-muted-foreground">{t("Sürüm {{n}}", { n: d.version })}</span>
                  )}
                </TableCell>
                <TableCell className="text-muted-foreground">{typeLabel(d.mime_type)}</TableCell>
                <TableCell className="text-right tabular-nums">{formatBytes(d.size_bytes)}</TableCell>
                <TableCell className="text-right tabular-nums">{formatNumber(d.page_count)}</TableCell>
                <TableCell className="max-w-80 whitespace-normal">
                  <DocumentStatus document={d} />
                </TableCell>
                <TableCell className="text-muted-foreground">{formatDateTime(d.updated_at)}</TableCell>
                {canManage && (
                  <TableCell className="text-right">
                    <DeleteDocumentButton document={d} />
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
