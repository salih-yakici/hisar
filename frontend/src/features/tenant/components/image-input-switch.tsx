import { useTranslation } from "react-i18next"

import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { SettingSwitchForm } from "@/components/shared/setting-switch-form"
import { useSetImageInputAllowed, useTenant } from "../hooks/use-tenant"

/**
 * Sohbette resim (GR, K4): kurumun bütün yollarında resmi açar ya da kapatır. Değer `/tenants/me`
 * `limits.image_input_allowed`, yazma `PUT /tenants/me/image-input`; onaysız, gerekçe isteğe bağlı, denetim kaydında.
 * `canEdit`: `platform.settings.manage` (yetki backend'de).
 */
export function ImageInputSwitch({ canEdit }: { canEdit: boolean }) {
  const { t } = useTranslation()
  const tenant = useTenant()
  const save = useSetImageInputAllowed()
  if (tenant.isPending) return <LoadingSkeleton rows={1} />
  if (tenant.isError) return <ErrorState error={tenant.error} onRetry={() => void tenant.refetch()} />
  return (
    <SettingSwitchForm
      title={t("Sohbette resim")}
      allowed={!!tenant.data.limits.image_input_allowed}
      canEdit={canEdit}
      description={(on) =>
        on
          ? t(
              "Açık. Kişiler sohbete PNG, JPEG ve WebP resim ekleyebilir; resim okuyabilen asistanlar ve genel asistan resmi görür. Resim gönderilmeden önce küçültülür, konum ve EXIF bilgisi silinir; konuşmayla birlikte saklanır ve konuşma silinince silinir."
            )
          : t("Kapalı. Kişiler sohbete resim ekleyemez.")
      }
      note={t(
        "Kapatınca resim hiçbir yoldan modele gitmez: portal, asistan API'si ve doğrudan model API'si. Eski konuşmalardaki resimler yalnız adıyla görünür. Değişiklik denetim kaydına yazılır."
      )}
      readOnlyNote={t("Bu ayarı kurum ayarlarını yönetme izni olan kişi değiştirir.")}
      save={save}
      savedText={(allowed) => (allowed ? t("Sohbette resim açıldı.") : t("Sohbette resim kapatıldı."))}
    />
  )
}
