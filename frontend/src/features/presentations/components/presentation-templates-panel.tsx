import { useTranslation } from "react-i18next"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { formatBytes, formatDate } from "@/lib/format"
import type { PresentationTemplate } from "../api"
import { usePresentationTemplates } from "../hooks"
import { TemplateActions } from "./template-actions"
import { TemplateUpload } from "./template-upload"

/**
 * Ayarlar › Kurum › Sunum şablonları (SM; maket kayıt §5). Kurumun .pptx / .potx şablonları; varsayılan yoksa
 * sunumlar Hisar şablonuyla çizilir. Görmek ve değiştirmek `docgen.templates.manage` (sayfa izinle gösterir).
 * `installed`: kurulumda sunum motoru açık mı (`/auth/me` features.presentations).
 */
export function PresentationTemplatesPanel({ installed }: { installed: boolean }) {
  const { t } = useTranslation()
  return (
    <section aria-labelledby="presentation-templates-title" className="flex flex-col gap-4">
      <div>
        <h2 id="presentation-templates-title" className="text-lg font-semibold">
          {t("Sunum şablonları")}
        </h2>
        <p className="max-w-3xl text-sm text-muted-foreground">
          {t(
            "Asistanların ürettiği sunumlar kurumun varsayılan şablonuyla çizilir; varsayılan yoksa Hisar şablonuyla. Logo kapak ve kapanış slaytında görünür."
          )}
        </p>
      </div>
      {!installed && (
        <p className="text-label text-muted-foreground">
          {t("Sunum motoru bu kurulumda henüz kapalı; şablon yüklemek ve sunum üretmek açılınca çalışır.")}
        </p>
      )}
      <Templates />
    </section>
  )
}

function Templates() {
  const { t } = useTranslation()
  const templates = usePresentationTemplates()
  if (templates.isPending) return <LoadingSkeleton rows={3} />
  if (templates.isError) return <ErrorState error={templates.error} onRetry={() => templates.refetch()} />
  if (templates.data.length === 0)
    return (
      <EmptyState
        description={t(
          "Henüz kurum şablonu yok; sunumlar Hisar şablonuyla çiziliyor. Kurumun .pptx ya da .potx şablonunu yükle, sunumlar kurumun görünümüyle çıksın."
        )}
        action={<TemplateUpload count={0} />}
      />
    )
  return (
    <div className="flex flex-col gap-4">
      <TemplateUpload count={templates.data.length} zone />
      <TemplatesTable templates={templates.data} />
    </div>
  )
}

function TemplatesTable({ templates }: { templates: PresentationTemplate[] }) {
  const { t } = useTranslation()
  return (
    <div className="overflow-x-auto rounded-lg border bg-card">
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>{t("Şablon")}</TableHead>
            <TableHead>{t("Logo")}</TableHead>
            <TableHead className="text-right">{t("Boyut")}</TableHead>
            <TableHead>{t("Yüklenme")}</TableHead>
            <TableHead>{t("Durum")}</TableHead>
            <TableHead>
              <span className="sr-only">{t("İşlemler")}</span>
            </TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {templates.map((tpl) => (
            <TableRow key={tpl.id}>
              <TableCell className="max-w-64 truncate font-medium">{tpl.name}</TableCell>
              <TableCell className="text-muted-foreground">{tpl.has_logo ? t("Var") : t("Yok")}</TableCell>
              <TableCell className="text-right tabular-nums">{formatBytes(tpl.size)}</TableCell>
              <TableCell className="text-muted-foreground">{formatDate(tpl.created_at)}</TableCell>
              <TableCell>{tpl.is_default && <StatusBadge tone="success">{t("Varsayılan")}</StatusBadge>}</TableCell>
              <TableCell className="text-right">
                <TemplateActions template={tpl} />
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  )
}
