/** "Sunum hazırla" kartı (SM; maket kayıt §5, `WebSearchCard` emsali): seçilince asistanın `tools` listesine
 * `create_presentation` girer. Koşuda araç yalnızca kurulumda sunum motoru (`/auth/me` features.presentations) ve
 * kurumda sunum hazırlama (`/tenants/me` limits.presentations_allowed, GY 9c) açıkken verilir. Yetenekler › Araçlar ›
 * Belge üretimi'nde tek satır (ATA); biri kapalıyken pasif ve rozetli, seçim silinmez (açılınca geri gelir), seçili kalmışsa
 * kapatılabilir; nedeni altında. Kurum notunda Ayarlar bağlantısı
 * yalnızca anahtarı değiştirebilene (`canManage`); öbürüne "kurum yöneticisi açar". */
import { Link } from "@tanstack/react-router"
import { useWatch } from "react-hook-form"
import { useTranslation } from "react-i18next"
import { PresentationIcon } from "lucide-react"
import { ToolRow } from "@/features/assistants/components/wizard/tool-row"
import type { Form } from "@/features/assistants/components/wizard/wizard-parts"
import { PRESENTATION_TOOL } from "@/lib/builtin-tools"
import { useTenantLimits } from "@/lib/tenant-limits/hooks"
import { StatusBadge } from "@/components/shared/status-badge"

export function PresentationCard({
  form,
  installed = false,
  canManage = false,
}: {
  form: Form
  installed?: boolean
  canManage?: boolean
}) {
  const { t } = useTranslation()
  // Kurum değeri yüklenene kadar önerilen varsayılan (açık); kapalı olduğu bilinince not
  const limits = useTenantLimits()
  const tenantOff = installed && !limits.presentations_allowed
  const tools = useWatch({ control: form.control, name: "tools" })
  const checked = tools.includes(PRESENTATION_TOOL)
  // Araçlar kutucuklarıyla aynı alan (`tools`); tek kayıtlı alan, değer yazımıyla
  const toggle = (on: boolean) =>
    form.setValue("tools", on ? [...tools, PRESENTATION_TOOL] : tools.filter((v) => v !== PRESENTATION_TOOL), {
      shouldDirty: true,
      shouldValidate: form.formState.isSubmitted,
    })
  return (
    <ToolRow
      icon={PresentationIcon}
      id="wz-presentation"
      title={t("Sunum hazırla")}
      help={t("İstenen sunumu kurum şablonuyla .pptx olarak üretir.")}
      detail={t(
        "Asistan sunumun slaytlarını planlar; sunum kurumun varsayılan şablonuyla, PowerPoint'te düzenlenebilir grafiklerle .pptx olarak üretilir ve sohbette indirilir. Varsayımlarını cevapta yazar."
      )}
      checked={checked}
      onChange={toggle}
      disabled={(!installed || tenantOff) && !checked}
      badges={
        !installed ? (
          <StatusBadge tone="neutral">{t("Kurulumda kapalı")}</StatusBadge>
        ) : (
          tenantOff && <StatusBadge tone="warning">{t("Kurumda kapalı")}</StatusBadge>
        )
      }
    >
      {tenantOff ? (
        <p className="text-label break-words text-warning">
          {canManage ? (
            <>
              {t("Kurumunda sunum hazırlama kapalı; açılana kadar asistan sunum hazırlamaz. Seçim saklanır.")}{" "}
              <Link
                to="/settings"
                search={{ section: "org" }}
                hash="presentation-templates"
                className="underline underline-offset-2"
              >
                {t("Ayarlar › Sunum şablonları")}
              </Link>
            </>
          ) : (
            t("Kurumunda sunum hazırlama kapalı; kurum yöneticisi açınca asistan sunum hazırlar. Seçim saklanır.")
          )}
        </p>
      ) : installed ? (
        <p className="text-label text-muted-foreground">
          {t("Şablon kurumun varsayılanıdır; yoksa Hisar şablonu.")}{" "}
          <Link
            to="/settings"
            search={{ section: "org" }}
            hash="presentation-templates"
            className="underline underline-offset-2"
          >
            {t("Ayarlar › Sunum şablonları")}
          </Link>
        </p>
      ) : (
        <p className="text-label text-muted-foreground">
          {t("Sunum hazırlama bu kurulumda henüz kapalı. Ayar saklanır; açılınca asistan sunum üretir.")}
        </p>
      )}
    </ToolRow>
  )
}
