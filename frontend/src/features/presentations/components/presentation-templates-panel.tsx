import { useId } from "react"
import { useTranslation } from "react-i18next"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { formatBytes, formatDate, formatNumber } from "@/lib/format"
import { translate } from "@/lib/i18n"
import type { PresentationTemplate } from "../api"
import { usePresentationTemplates } from "../hooks"
import { LAYOUT_LABELS } from "../layouts"
import { PresentationsSwitch } from "./presentations-switch"
import { TemplateActions } from "./template-actions"
import { TemplateUpload } from "./template-upload"

/**
 * Ayarlar › Kurum › Sunum şablonları (SM; maket kayıt §5). Kurumun .pptx / .potx şablonları; varsayılan yoksa
 * sunumlar Hisar şablonuyla çizilir. Görmek ve değiştirmek `docgen.templates.manage` (sayfa izinle gösterir).
 * `installed`: kurulumda sunum motoru açık mı (`/auth/me` features.presentations). Kapalıyken liste yine gösterilir
 * (sunucu motorsuz döner); yalnızca yükleme pasif ve nota bağlı. Hata kutusu yalnızca gerçek liste hatasında.
 * Başta kurumun sunum anahtarı (GY 9c; `canEdit` = `docgen.templates.manage`); şablon listesi anahtardan bağımsız.
 */
export function PresentationTemplatesPanel({ installed, canEdit }: { installed: boolean; canEdit: boolean }) {
  const { t } = useTranslation()
  const offNote = useId()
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
        <p id={offNote} className="text-label text-muted-foreground">
          {t("Sunum motoru bu kurulumda henüz kapalı; şablon yüklemek ve sunum üretmek açılınca çalışır.")}
        </p>
      )}
      <PresentationsSwitch canEdit={canEdit} disabledBy={installed ? undefined : offNote} />
      <Templates disabledBy={installed ? undefined : offNote} />
    </section>
  )
}

/** `disabledBy`: sunum motoru kapalıyken yüklemeyi pasifleştiren notun kimliği. */
function Templates({ disabledBy }: { disabledBy?: string }) {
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
        action={<TemplateUpload count={0} disabledBy={disabledBy} />}
      />
    )
  return (
    <div className="flex flex-col gap-4">
      <TemplateUpload count={templates.data.length} zone disabledBy={disabledBy} />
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
            <TableHead>{t("Yerleşimler")}</TableHead>
            <TableHead>{t("Yükleyen")}</TableHead>
            <TableHead>{t("Tarih")}</TableHead>
            <TableHead>{t("Logo")}</TableHead>
            <TableHead className="hidden text-right lg:table-cell">{t("Boyut")}</TableHead>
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
              <TableCell className={tpl.layouts.missing.length ? "text-muted-foreground" : "text-success"}>
                {layoutsText(tpl.layouts)}
              </TableCell>
              <TableCell className="max-w-56 truncate text-muted-foreground">{tpl.created_by ?? "—"}</TableCell>
              <TableCell className="whitespace-nowrap text-muted-foreground">{formatDate(tpl.created_at)}</TableCell>
              <TableCell className="text-muted-foreground">{tpl.has_logo ? t("Var") : t("Yok")}</TableCell>
              <TableCell className="hidden text-right tabular-nums lg:table-cell">{formatBytes(tpl.size)}</TableCell>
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

/** "12 / 12" ya da "11 / 12 · Zaman çizelgesi yok" (maket): eksik yerleşimler Türkçe adıyla, katalog sırasıyla. */
function layoutsText(layouts: PresentationTemplate["layouts"]): string {
  const ratio = `${formatNumber(layouts.covered)} / ${formatNumber(layouts.total)}`
  if (!layouts.missing.length) return ratio
  const names = layouts.missing.map((id) => translate(LAYOUT_LABELS[id])).join(", ")
  return translate("{{ratio}} · {{names}} yok", { ratio, names })
}
