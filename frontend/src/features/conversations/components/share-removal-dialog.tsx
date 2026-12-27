import { useTranslation } from "react-i18next"

import { ConfirmDialog } from "@/components/shared/confirm-dialog"
import type { removedFrom } from "../share-draft"

/** Kaydetmeden önce erişimi kalkanların onayı (PPY maketi). Vazgeçince Paylaş penceresindeki taslak durur. */
export function ShareRemovalDialog({
  removed: { users, groups, org },
  open,
  onOpenChange,
  onConfirm,
}: {
  removed: ReturnType<typeof removedFrom>
  open: boolean
  onOpenChange: (open: boolean) => void
  onConfirm: () => void
}) {
  const { t } = useTranslation()
  const names = [...users.map((u) => u.email), ...groups.map((g) => g.path)]
  const onlyOrg = org && names.length === 0
  const title = onlyOrg
    ? t("Proje tüm kuruma kapatılsın mı?")
    : names.length === 1
      ? t("{{name}} erişimi kaldırılsın mı?", { name: names[0] })
      : t("{{count}} erişim kaldırılsın mı?", { count: names.length })
  return (
    <ConfirmDialog
      open={open}
      onOpenChange={onOpenChange}
      title={title}
      description={
        <>
          {names.length > 1 && <p className="break-all">{names.join(", ")}</p>}
          <p>
            {onlyOrg
              ? t(
                  "Yalnızca eklediğin kişiler ve departmanlar projeyi görmeye devam eder. Ötekiler projeyi, talimatı ve prompt'ları artık göremez."
                )
              : t(
                  "Projeyi, talimatı ve prompt'ları artık göremezler. Başka bir yoldan erişimi olanlar görmeye devam eder."
                )}
          </p>
          {org && !onlyOrg && <p>{t("Proje tüm kuruma da kapatılır.")}</p>}
          <p>
            {t(
              "Bu projede açtıkları sohbetler silinmez, kendi geçmişlerinde kalır. Yeni cevaplara proje talimatı eklenmez."
            )}
          </p>
        </>
      }
      confirmLabel={onlyOrg ? t("Kuruma kapat") : t("Erişimi kaldır")}
      pendingLabel={t("Kaydediliyor…")}
      onConfirm={(close) => {
        close()
        onConfirm()
      }}
    />
  )
}
