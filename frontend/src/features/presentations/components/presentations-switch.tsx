import { useTranslation } from "react-i18next"

import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { SettingSwitchForm } from "@/components/shared/setting-switch-form"
import { useSetPresentationsAllowed, useTenantMe } from "../hooks"

/**
 * Kurumda sunum hazırlama (GY 9c, kabul 10): kurumun bütün asistanlarında ve genel sohbette sunumu açar ya da kapatır;
 * asistanlardaki seçim saklanır. Değer `/tenants/me` `limits.presentations_allowed`, yazma
 * `PUT /tenants/me/presentations`; açma ve kapama onaysız (veri binadan çıkmaz), gerekçe isteğe bağlı, denetim
 * kaydında. `canEdit`: `docgen.templates.manage`. `disabledBy`: kurulumda sunum motoru kapalıyken anahtarı
 * pasifleştiren notun kimliği. Kodla üretilen .pptx bu anahtarın kapsamında değil (kayıt §23): not açıkça yazar.
 */
export function PresentationsSwitch({ canEdit, disabledBy }: { canEdit: boolean; disabledBy?: string }) {
  const { t } = useTranslation()
  const tenant = useTenantMe()
  const save = useSetPresentationsAllowed()
  if (tenant.isPending) return <LoadingSkeleton rows={1} />
  if (tenant.isError) return <ErrorState error={tenant.error} onRetry={() => void tenant.refetch()} />
  return (
    <SettingSwitchForm
      title={t("Kurumda sunum hazırlama")}
      allowed={!!tenant.data.limits.presentations_allowed}
      canEdit={canEdit && !disabledBy}
      disabledBy={disabledBy}
      description={(on) =>
        on
          ? t("Açık. Sunum hazırla seçili asistanlar ve sunumu açık genel sohbet sunum hazırlar.")
          : t("Kapalı. Hiçbir asistan sunum hazırlamaz; asistanlardaki seçim saklanır, açılınca geri gelir.")
      }
      note={t(
        "Bu anahtar kodla üretilen dosyaları kapsamaz: kod çalıştırma açık asistanlar kodla dosya (.pptx dahil) üretebilir; onu kod çalıştırma anahtarı kapatır."
      )}
      readOnlyNote={t("Bu ayarı sunum şablonlarını yönetme izni olan kişi değiştirir.")}
      save={save}
      savedText={(allowed) => (allowed ? t("Sunum hazırlama açıldı.") : t("Sunum hazırlama kapatıldı."))}
    />
  )
}
