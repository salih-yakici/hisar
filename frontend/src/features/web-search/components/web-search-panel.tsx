import { useState } from "react"
import { SearchIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { ConfirmDialog } from "@/components/shared/confirm-dialog"
import { ErrorState } from "@/components/shared/error-state"
import { InlineError } from "@/components/shared/inline-error"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Switch } from "@/components/ui/switch"
import { formatLimit } from "@/lib/limits/labels"
import type { WebSearchSettings } from "@/lib/web-search/api"
import { useSetWebSearchAllowed, useWebSearchSettings } from "@/lib/web-search/hooks"
import { TRANSFER_NOTE } from "@/lib/web-search/transfer-note"

/**
 * İnternette arama (WA, ADR-107 Karar 1): asistanların internette araması kurumun kararıdır, varsayılan kapalı.
 * Açma / kapama `harness.tasks.limits` izinli kişide (varsayılan kurum sahibi), değişiklik denetim kaydında; aylık
 * sınır platformun, burada yalnızca görünür. Açmak yurt dışı aktarım notunu taşıyan onayla, kapatmak onaysız.
 */
export function WebSearchPanel({ canEdit, installed }: { canEdit: boolean; installed: boolean }) {
  const { t } = useTranslation()
  const settings = useWebSearchSettings()
  return (
    <section
      id="web-search"
      aria-labelledby="web-search-title"
      className="flex scroll-mt-20 flex-col gap-4 rounded-xl border bg-card p-5 shadow-xs"
    >
      <div className="flex items-start gap-4">
        <span className="flex size-11 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
          <SearchIcon aria-hidden className="size-5" />
        </span>
        <div className="flex min-w-0 flex-1 flex-col gap-0.5">
          <h2 id="web-search-title" className="text-base font-semibold">
            {t("İnternette arama")}
          </h2>
          <p className="text-sm text-muted-foreground">
            {t(
              'Açıkken, asistan ayarında "İnternette ara" seçili asistanlar internette arar ve cevapta kaynak adresini gösterir. Sayfa açmaz; sayfa açmak web tarayıcısının işidir.'
            )}
          </p>
        </div>
      </div>
      {settings.isPending ? (
        <LoadingSkeleton rows={2} />
      ) : settings.isError ? (
        <ErrorState error={settings.error} onRetry={() => void settings.refetch()} />
      ) : (
        <Setting settings={settings.data} canEdit={canEdit && settings.data.editable} installed={installed} />
      )}
    </section>
  )
}

function Setting({
  settings: s,
  canEdit,
  installed,
}: {
  settings: WebSearchSettings
  canEdit: boolean
  installed: boolean
}) {
  const { t } = useTranslation()
  const set = useSetWebSearchAllowed()
  const [confirming, setConfirming] = useState(false)
  const change = (on: boolean) => {
    if (set.isPending) return
    if (on) return setConfirming(true)
    set.mutate(false, { onSuccess: () => toast.success(t("İnternette arama kapatıldı.")) })
  }
  return (
    <>
      <div className="flex items-start justify-between gap-4 rounded-lg border p-4">
        <div className="flex min-w-0 flex-col gap-1">
          <label htmlFor="web-search-allowed" className="text-sm font-medium">
            {t("Asistanlar internette arayabilir")}
          </label>
          <p id="web-search-allowed-description" className="text-label break-words text-muted-foreground">
            {s.allowed
              ? t("Açık. Yalnızca İnternette ara seçili asistanlar arar.")
              : t("Kapalı. Açmadıkça hiçbir asistan internette aramaz.")}
          </p>
        </div>
        <Switch
          id="web-search-allowed"
          aria-describedby="web-search-allowed-description"
          checked={s.allowed}
          onCheckedChange={change}
          disabled={!canEdit || set.isPending}
        />
      </div>
      <p className="rounded-lg bg-secondary/60 px-3 py-2 text-label break-words">{t(TRANSFER_NOTE)}</p>
      <dl className="flex flex-wrap gap-x-2 text-sm">
        <dt className="text-muted-foreground">{t("Aylık arama sınırı (kurum geneli, platform belirler):")}</dt>
        <dd className="font-medium tabular-nums">{formatLimit("web_searches_per_month", s.monthly_limit)}</dd>
      </dl>
      {!installed && (
        <p className="text-label text-muted-foreground">
          {t("İnternette arama bu kurulumda henüz kapalı. Ayar saklanır; kurulumda açılınca geçerli olur.")}
        </p>
      )}
      {!canEdit && (
        <p className="text-label text-muted-foreground">
          {t("Bu ayarı kurum sahibi ya da görev ayarlarını değiştirme izni olan kişi değiştirir.")}
        </p>
      )}
      {set.isError && !confirming && <InlineError error={set.error} />}
      <ConfirmDialog
        open={confirming}
        onOpenChange={setConfirming}
        title={t("Asistanlar internette arayabilsin mi?")}
        description={
          <>
            <p>{t(TRANSFER_NOTE)}</p>
            <ul className="list-disc space-y-1 pl-5">
              <li>{t("Arama yalnızca asistan ayarında İnternette ara seçili asistanlarda yapılır.")}</li>
              <li>{t("Maskeleme yapılamazsa arama yapılmaz.")}</li>
              <li>{t("Bu değişiklik denetim kaydına yazılır; istediğin an kapatabilirsin.")}</li>
            </ul>
          </>
        }
        confirmLabel={t("İnternette aramayı aç")}
        pendingLabel={t("Açılıyor…")}
        destructive={false}
        mutation={set}
        onConfirm={(close) =>
          set.mutate(true, {
            onSuccess: () => {
              close()
              toast.success(t("İnternette arama açıldı."))
            },
          })
        }
      />
    </>
  )
}
