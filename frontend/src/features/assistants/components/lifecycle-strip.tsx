import { useState } from "react"
import { ArrowUpRightIcon, CheckIcon, FlaskConicalIcon, RocketIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { InlineError } from "@/components/shared/inline-error"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { formatDateTime } from "@/lib/format"
import { usePublishCheck } from "@/features/assistants/hooks/use-assistants"
import type { Assistant } from "@/features/assistants/types"
import { PromoteDialog } from "@/features/assistants/components/lifecycle/promote-dialog"
import { PublishDialog } from "@/features/assistants/components/lifecycle/publish-dialog"

/**
 * Yaşam döngüsü şeridi (ADR-043): kanallar (Sohbet, API, gömülü pencere) yayındaki sürümü çalıştırır; formda
 * kaydedilen taslaktır. Şerit hangisinin nerede olduğunu söyler, yayını başlatır. Yayın düğmeleri (Yayınla, Teste
 * yayınla, Üretime al) `canPublish` ile: `düzenler` kademesi ya da `studio.assistants.publish` izni (YT3 K8).
 * Taslağı kaydetmenin tek yeri burasıdır (`canManage`, TPD); sayfa kayınca uygulama başlığının altında kalır.
 */
export function LifecycleStrip({
  assistant,
  canManage,
  canPublish,
  formDirty,
  saving,
  saveError,
  onSave,
}: {
  assistant: Assistant
  /** Taslağı düzenleyebilir mi: yalnız ona "Taslağı kaydet" görünür */
  canManage: boolean
  /** Yayınlayabilir mi: rota kademe ve izinden hesaplar (rol adına bakılmaz) */
  canPublish: boolean
  formDirty: boolean
  saving: boolean
  /** Alana bağlı olmayan kayıt hatası: kaydet düğmesinin yanında, kayınca da görünür */
  saveError?: string
  onSave: () => void
}) {
  const { t } = useTranslation()
  const [open, setOpen] = useState<"all" | "test" | null>(null)
  const [promoting, setPromoting] = useState(false)
  const published = assistant.published_version != null
  // Test ortamı (ADR-047): test etiketi üretimden farklı sürümdeyse şeritte görünür, üretime alınabilir
  const testAhead = assistant.test_version != null && assistant.test_version !== assistant.published_version
  // Tanım aynı olsa da seçili skill'in yeni sürümü yayına çıkabilir (ADR-045): karar yayın kontrolünden
  const check = usePublishCheck(assistant.id, canPublish && published)
  const changed = assistant.has_unpublished_changes || !!check.data?.has_changes
  return (
    <div className="sticky top-16 z-10 flex flex-wrap items-center gap-x-3 gap-y-2 rounded-xl border bg-card px-4 py-3 shadow-xs">
      <RocketIcon aria-hidden className="size-4 text-muted-foreground" />
      {published ? (
        <span className="text-sm">
          <span className="font-medium">{t("Yayında: v{{version}}", { version: assistant.published_version })}</span>
          {assistant.published_at && (
            <span className="text-muted-foreground"> · {formatDateTime(assistant.published_at)}</span>
          )}
        </span>
      ) : (
        <span className="text-sm font-medium">{t("Yayınlanmadı")}</span>
      )}
      {testAhead && (
        <StatusBadge tone="neutral">
          <FlaskConicalIcon aria-hidden className="size-3.5" />
          {t("Testte: v{{version}}", { version: assistant.test_version })}
        </StatusBadge>
      )}
      {!published ? (
        <StatusBadge tone="warning">{t("Sohbet, API ve gömülü pencerede kapalı")}</StatusBadge>
      ) : (
        changed &&
        !formDirty && (
          <StatusBadge tone="warning">
            {assistant.has_unpublished_changes ? t("Yayınlanmamış değişiklik var") : t("Skill'lerin yeni sürümü var")}
          </StatusBadge>
        )
      )}
      {canManage && (
        <span aria-live="polite" className="inline-flex">
          {formDirty ? (
            <StatusBadge tone="warning">{t("Kaydedilmemiş değişiklik var.")}</StatusBadge>
          ) : (
            <span className="sr-only">{t("Taslak kayıtlı.")}</span>
          )}
        </span>
      )}
      {(canManage || canPublish) && (
        <div className="flex w-full flex-wrap items-center gap-2.5 sm:ml-auto sm:w-auto max-sm:[&_svg]:hidden max-sm:[&>button]:flex-1">
          {canPublish && testAhead && (
            <Button type="button" size="sm" variant="outline" onClick={() => setPromoting(true)}>
              <ArrowUpRightIcon aria-hidden /> {t("Üretime al")}
            </Button>
          )}
          {canManage && (
            <Button
              type="button"
              size="sm"
              variant={formDirty ? "default" : "outline"}
              disabled={saving || !formDirty}
              onClick={onSave}
            >
              <CheckIcon aria-hidden /> {saving ? t("Kaydediliyor…") : t("Taslağı kaydet")}
            </Button>
          )}
          {canPublish && (
            <>
              <Button
                type="button"
                size="sm"
                variant="outline"
                disabled={formDirty || !changed}
                onClick={() => setOpen("test")}
              >
                <FlaskConicalIcon aria-hidden /> {t("Teste yayınla")}
              </Button>
              <Button
                type="button"
                size="sm"
                variant={formDirty ? "outline" : "default"}
                disabled={formDirty || !changed}
                onClick={() => setOpen("all")}
              >
                <RocketIcon aria-hidden /> {t("Yayınla")}
              </Button>
            </>
          )}
        </div>
      )}
      {formDirty && saveError && <InlineError className="w-full">{saveError}</InlineError>}
      {canPublish && (
        <PublishDialog
          assistant={assistant}
          target={open ?? "all"}
          open={open != null}
          onOpenChange={(next) => !next && setOpen(null)}
        />
      )}
      {canPublish && testAhead && <PromoteDialog assistant={assistant} open={promoting} onOpenChange={setPromoting} />}
    </div>
  )
}
