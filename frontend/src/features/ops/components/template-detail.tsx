import type { ReactNode } from "react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { PageHeader } from "@/components/shared/page-header"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { formatDateTime } from "@/lib/format"
import { enumMap } from "@/lib/enum-map"
import { k } from "@/lib/i18n"
import { opsTemplateEventOutActionValues } from "@/lib/ops-api-types.gen"
import { usePublishTemplate, useUpdateTemplateAudience, useTemplate, useWithdrawTemplate } from "../hooks"
import type { OpsTemplateCard, OpsTemplateDetail } from "../types"
import { ReasonDialog } from "./reason-dialog"
import { TemplateAudienceDialog } from "./template-audience-dialog"
import { TemplateDraftEditor } from "./template-draft-editor"
import { TEMPLATE_STATUS } from "./templates-panel"
import { InlineError } from "@/components/shared/inline-error"

const ACTIONS = enumMap(opsTemplateEventOutActionValues)<string>({
  draft_saved: k("Taslak kaydedildi"),
  published: k("Yayımlandı"),
  audience_changed: k("Hedef değişti"),
  withdrawn: k("Geri çekildi"),
})

/** Şablon ayrıntısı (SK): durum, kart önizlemesi (rotadan: özellikler birbirini içe aktarmaz), taslak, yayım, hedef,
 * geri çekme, sürümler ve işlem kaydı. Yayımlanan sürüm değişmez; geri çekilen şablondan yeni kurulum yapılmaz. */
export function TemplateDetail({ slug, preview }: { slug: string; preview: (card: OpsTemplateCard) => ReactNode }) {
  const { t } = useTranslation()
  const detail = useTemplate(slug)
  if (detail.isPending)
    return (
      <div className="flex flex-col gap-6">
        <PageHeader title={slug} />
        <LoadingSkeleton rows={4} />
      </div>
    )
  if (detail.isError)
    return (
      <div className="flex flex-col gap-6">
        <PageHeader title={slug} />
        <ErrorState error={detail.error} onRetry={() => void detail.refetch()} />
      </div>
    )
  const d = detail.data
  const s = TEMPLATE_STATUS[d.status]
  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title={d.card?.name ?? d.slug}
        description={t("{{slug}} · oluşturan {{by}} · güncellendi {{when}}", {
          slug: d.slug,
          by: d.created_by,
          when: formatDateTime(d.updated_at),
        })}
        actions={<TemplateActions template={d} />}
      />
      <div className="flex flex-wrap items-center gap-2 text-sm">
        <StatusBadge tone={s.tone}>{t(s.label)}</StatusBadge>
        {d.latest_version != null && (
          <span className="text-muted-foreground">{t("Son sürüm v{{n}}", { n: d.latest_version })}</span>
        )}
        {d.status !== "draft" && (
          <span className="text-muted-foreground">
            {d.audience === "all"
              ? t("Hedef: bütün kurumlar")
              : t("Hedef: {{tenants}}", { tenants: d.audience_tenants.join(", ") })}
          </span>
        )}
        {d.latest_version != null && d.unpublished_changes && (
          <StatusBadge tone="warning">{t("Yayımlanmamış değişiklik")}</StatusBadge>
        )}
      </div>
      {d.problem && (
        <InlineError className="rounded-lg border border-destructive/30 bg-destructive/10 p-3 text-sm">
          {t("Taslak bugünkü katalog kurallarına uymuyor: {{problem}}", { problem: d.problem })}
        </InlineError>
      )}
      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,24rem)]">
        <TemplateDraftEditor key={d.updated_at} template={d} />
        <div className="flex flex-col gap-6">
          {d.card && (
            <section aria-label={t("Katalog kartı önizlemesi")} className="flex flex-col gap-2">
              <h2 className="text-sm font-medium text-muted-foreground">{t("Kurumların göreceği kart (taslak)")}</h2>
              {preview(d.card)}
            </section>
          )}
          <History template={d} />
        </div>
      </div>
    </div>
  )
}

function TemplateActions({ template: d }: { template: OpsTemplateDetail }) {
  const { t } = useTranslation()
  const publish = usePublishTemplate()
  const audience = useUpdateTemplateAudience()
  const withdraw = useWithdrawTemplate()
  const initial = { audience: d.audience, tenants: d.audience_tenants }
  const canPublish = !d.problem && (d.status !== "published" || d.unpublished_changes)
  return (
    <>
      {d.status === "published" && (
        <>
          <TemplateAudienceDialog
            trigger={<Button variant="outline">{t("Hedefi değiştir")}</Button>}
            title={t("{{name}} kimlere görünsün?", { name: d.card?.name ?? d.slug })}
            description={t("Sürüm açılmaz. Hedeften çıkan kurumun var olan asistanları çalışmaya devam eder.")}
            confirmLabel={t("Hedefi kaydet")}
            initial={initial}
            pending={audience.isPending}
            error={audience.error}
            onReset={() => audience.reset()}
            onConfirm={(v, close) =>
              audience.mutate(
                { slug: d.slug, ...v },
                {
                  onSuccess: () => {
                    toast.success(t("Hedef kaydedildi."))
                    close()
                  },
                }
              )
            }
          />
          <ReasonDialog
            trigger={<Button variant="outline">{t("Geri çek")}</Button>}
            title={t("{{name}} geri çekilsin mi?", { name: d.card?.name ?? d.slug })}
            description={t(
              "Kurumlar bu şablondan yeni asistan kuramaz; kurulmuş asistanlar çalışmaya devam eder. Gerekçe işlem kaydına yazılır."
            )}
            confirmLabel={t("Geri çek")}
            pendingLabel={t("Geri çekiliyor…")}
            placeholder={t("Örn. yerine yeni şablon yayımlandı")}
            pending={withdraw.isPending}
            error={withdraw.error}
            onReset={() => withdraw.reset()}
            onConfirm={(reason, close) =>
              withdraw.mutate(
                { slug: d.slug, reason },
                {
                  onSuccess: () => {
                    toast.success(t("Şablon geri çekildi."))
                    close()
                  },
                }
              )
            }
          />
        </>
      )}
      <TemplateAudienceDialog
        trigger={<Button disabled={!canPublish}>{t("Yayımla")}</Button>}
        title={t("v{{n}} yayımlansın mı?", { n: (d.latest_version ?? 0) + 1 })}
        description={t(
          "Taslak yeni sürüm olarak yayımlanır ve değişmez. Hedefteki kurumlar şablonu kataloglarında görür; bu şablondan kurulmuş asistanların sayfasında yeni sürüm bildirimi çıkar."
        )}
        confirmLabel={t("Yayımla")}
        initial={initial}
        pending={publish.isPending}
        error={publish.error}
        onReset={() => publish.reset()}
        onConfirm={(v, close) =>
          publish.mutate(
            { slug: d.slug, ...v },
            {
              onSuccess: (saved) => {
                toast.success(t("v{{n}} yayımlandı.", { n: saved.latest_version }))
                close()
              },
            }
          )
        }
      />
    </>
  )
}

function History({ template: d }: { template: OpsTemplateDetail }) {
  const { t } = useTranslation()
  return (
    <section aria-labelledby="history-title" className="flex flex-col gap-3 rounded-xl border bg-card p-5 shadow-xs">
      <h2 id="history-title" className="text-base font-semibold">
        {t("Geçmiş")}
      </h2>
      {d.events.length === 0 ? (
        <p className="text-sm text-muted-foreground">{t("Henüz işlem yok.")}</p>
      ) : (
        <ol className="flex flex-col gap-3 text-label">
          {d.events.map((e, i) => (
            <li key={`${e.at}-${i}`} className="flex flex-col gap-0.5">
              <span className="font-medium">
                {t(ACTIONS[e.action])}
                {e.version != null && ` · v${e.version}`}
              </span>
              <span className="break-words text-muted-foreground">
                {e.actor} · {formatDateTime(e.at)}
                {e.audience &&
                  ` · ${e.audience === "all" ? t("bütün kurumlar") : t("{{count}} kurum", { count: e.tenants ?? 0 })}`}
              </span>
              {e.reason && <span className="break-words text-muted-foreground">{e.reason}</span>}
            </li>
          ))}
        </ol>
      )}
    </section>
  )
}
