/** SSO özeti ve açma / kapama. */
import { useTranslation } from "react-i18next"
import { toast } from "sonner"
import { StatusBadge } from "@/components/shared/status-badge"
import { ConfirmDialog } from "@/components/shared/confirm-dialog"
import { Button } from "@/components/ui/button"
import { errorMessage } from "@/lib/errors"
import { SSO_PROVIDERS } from "@/lib/sso"
import { useUpdateSsoEnabled } from "@/features/tenant/hooks/use-tenant"
import type { Sso } from "@/features/tenant/types"

export function ConfigSummary({ sso }: { sso: Sso }) {
  const { t } = useTranslation()
  const c = sso.config
  if (!c) return null
  return (
    <dl className="grid gap-x-6 gap-y-2 rounded-md bg-muted/50 p-3 text-label sm:grid-cols-[max-content_1fr]">
      <dt className="text-muted-foreground">{t("Sağlayıcı")}</dt>
      <dd>
        {t(SSO_PROVIDERS[c.provider])} · {c.protocol.toUpperCase()}
      </dd>
      <dt className="text-muted-foreground">{t("Meta veri adresi")}</dt>
      <dd className="font-mono break-all" translate="no">
        {c.metadata_url}
      </dd>
      <dt className="text-muted-foreground">{t("Alan adı")}</dt>
      <dd>
        <span className="font-mono" translate="no">
          {c.domain}
        </span>{" "}
        <StatusBadge tone={c.domain_verified ? "success" : "warning"}>
          {c.domain_verified ? t("Doğrulandı") : t("Doğrulanmadı")}
        </StatusBadge>
      </dd>
      {c.client_id && (
        <>
          <dt className="text-muted-foreground">{t("İstemci kimliği")}</dt>
          <dd className="font-mono break-all" translate="no">
            {c.client_id}
          </dd>
        </>
      )}
    </dl>
  )
}
export function EnableToggle({ enabled }: { enabled: boolean }) {
  const { t } = useTranslation()
  const set = useUpdateSsoEnabled()
  const toggle = () =>
    set.mutate(!enabled, {
      onSuccess: () => toast.success(enabled ? t("Kurumsal giriş kapatıldı.") : t("Kurumsal giriş açıldı.")),
      onError: (e) => toast.error(errorMessage(e)),
    })
  if (!enabled)
    return (
      <Button size="sm" disabled={set.isPending} onClick={toggle}>
        {t("Aç")}
      </Button>
    )
  return (
    <ConfirmDialog
      title={t("Kurumsal giriş kapatılsın mı?")}
      description={t(
        "Sağlayıcınızla gelen girişler kuruma bağlanmaz; SSO ile eklenen kişiler parola belirleyene kadar giremez. İstediğin zaman yeniden açabilirsin."
      )}
      confirmLabel={t("Kapat")}
      pendingLabel={t("Kapatılıyor…")}
      destructive={false}
      mutation={set}
      onConfirm={(close) =>
        set.mutate(false, {
          onSuccess: () => {
            close()
            toast.success(t("Kurumsal giriş kapatıldı."))
          },
        })
      }
      trigger={
        <Button variant="outline" size="sm" disabled={set.isPending}>
          {t("Kapat")}
        </Button>
      }
    />
  )
}
