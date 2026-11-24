import { Link } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { formatDateTime } from "@/lib/format"
import { enumMap } from "@/lib/enum-map"
import { k } from "@/lib/i18n"
import { opsTemplateDetailOutStatusValues } from "@/lib/ops-api-types.gen"
import type { StatusTone } from "@/components/shared/status-badge"
import { useTemplates } from "../hooks"
import type { OpsTemplateRow } from "../types"

export const TEMPLATE_STATUS = enumMap(opsTemplateDetailOutStatusValues)<{ label: string; tone: StatusTone }>({
  draft: { label: k("Taslak"), tone: "warning" },
  published: { label: k("Yayında"), tone: "success" },
  withdrawn: { label: k("Geri çekildi"), tone: "neutral" },
})

/** Şablon kataloğu (SK): konsoldan yayımlananlar önce, yerleşik (dosya) şablonlar salt okunur; kullanım yalnızca sayı. */
export function TemplatesPanel() {
  const { t } = useTranslation()
  const templates = useTemplates()
  if (templates.isPending) return <LoadingSkeleton rows={5} />
  if (templates.isError) return <ErrorState error={templates.error} onRetry={() => void templates.refetch()} />
  const rows = templates.data
  const console = rows.filter((r) => r.source === "console")
  return (
    <div className="flex flex-col gap-4">
      {console.length === 0 && (
        <EmptyState
          description={t(
            "Konsoldan henüz şablon yayımlanmadı. Bir kurumdan dışa aktarılan YAML'ı ya da yeni bir şablonu yükle; seçtiğin kurumların kataloğunda görünür."
          )}
          action={
            <Button asChild>
              <Link to="/ops/templates/new">{t("İlk şablonu yükle")}</Link>
            </Button>
          }
        />
      )}
      <p className="text-sm text-muted-foreground" aria-live="polite">
        {t("{{console}} konsol şablonu · {{builtin}} yerleşik", {
          console: console.length,
          builtin: rows.length - console.length,
        })}
      </p>
      <TemplateCards rows={rows} />
      <TemplateTable rows={rows} />
    </div>
  )
}

function TemplateName({ row }: { row: OpsTemplateRow }) {
  const body = (
    <>
      <span className="truncate font-medium">{row.name}</span>
      <span className="truncate font-mono text-xs text-muted-foreground" translate="no">
        {row.slug}
      </span>
    </>
  )
  if (row.source === "builtin") return <span className="flex min-w-0 flex-col">{body}</span>
  return (
    <Link
      to="/ops/templates/$slug"
      params={{ slug: row.slug }}
      className="flex min-w-0 flex-col rounded-sm outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
    >
      {body}
    </Link>
  )
}

function TemplateStatus({ row }: { row: OpsTemplateRow }) {
  const { t } = useTranslation()
  if (row.source === "builtin") return <StatusBadge tone="neutral">{t("Yerleşik")}</StatusBadge>
  const s = TEMPLATE_STATUS[row.status ?? "draft"]
  return <StatusBadge tone={s.tone}>{t(s.label)}</StatusBadge>
}

function useAudienceText() {
  const { t } = useTranslation()
  return (row: OpsTemplateRow) =>
    row.source === "builtin" || row.audience === "all"
      ? t("Bütün kurumlar")
      : t("{{count}} kurum", { count: row.audience_tenants })
}

function TemplateTable({ rows }: { rows: OpsTemplateRow[] }) {
  const { t } = useTranslation()
  const audience = useAudienceText()
  return (
    <div className="hidden rounded-lg border bg-card md:block">
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>{t("Şablon")}</TableHead>
            <TableHead>{t("Kategori")}</TableHead>
            <TableHead>{t("Durum")}</TableHead>
            <TableHead className="text-right">{t("Sürüm")}</TableHead>
            <TableHead>{t("Hedef")}</TableHead>
            <TableHead className="text-right">{t("Kullanan kurum")}</TableHead>
            <TableHead className="text-right">{t("Asistan")}</TableHead>
            <TableHead>{t("Güncellendi")}</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {rows.map((r) => (
            <TableRow key={`${r.source}-${r.slug}`}>
              <TableCell className="max-w-72">
                <TemplateName row={r} />
              </TableCell>
              <TableCell>{r.category}</TableCell>
              <TableCell>
                <TemplateStatus row={r} />
              </TableCell>
              <TableCell className="text-right tabular-nums">{r.latest_version ?? "—"}</TableCell>
              <TableCell>{r.status === "draft" ? "—" : audience(r)}</TableCell>
              <TableCell className="text-right tabular-nums">{r.tenants}</TableCell>
              <TableCell className="text-right tabular-nums">{r.assistants}</TableCell>
              <TableCell className="text-muted-foreground">
                {r.updated_at ? formatDateTime(r.updated_at) : "—"}
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  )
}

function TemplateCards({ rows }: { rows: OpsTemplateRow[] }) {
  const { t } = useTranslation()
  const audience = useAudienceText()
  return (
    <ul className="flex flex-col gap-3 md:hidden">
      {rows.map((r) => (
        <li key={`${r.source}-${r.slug}`} className="flex flex-col gap-3 rounded-lg border bg-card p-4">
          <div className="flex items-start justify-between gap-3">
            <TemplateName row={r} />
            <TemplateStatus row={r} />
          </div>
          <p className="text-sm text-muted-foreground">
            {r.status === "draft"
              ? t("Henüz yayımlanmadı")
              : t("{{audience}} · {{tenants}} kurumda {{assistants}} asistan", {
                  audience: audience(r),
                  tenants: r.tenants,
                  assistants: r.assistants,
                })}
          </p>
        </li>
      ))}
    </ul>
  )
}
