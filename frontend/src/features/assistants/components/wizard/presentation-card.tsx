/** "Sunum hazırla" kartı (SM; maket kayıt §5, `WebSearchCard` emsali): seçilince asistanın `tools` listesine
 * `create_presentation` girer. Koşuda araç yalnızca kurulumda sunum motoru açıkken (`/auth/me` features.presentations)
 * verilir; kapalıyken kart pasif, seçili kalmışsa kapatılabilir. */
import { Link } from "@tanstack/react-router"
import { useWatch } from "react-hook-form"
import { PresentationIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { CapabilityToggle } from "@/features/assistants/components/wizard/wizard-parts"
import type { Form } from "@/features/assistants/components/wizard/wizard-parts"
import { PRESENTATION_TOOL } from "@/features/assistants/tools"

export function PresentationCard({ form, installed = false }: { form: Form; installed?: boolean }) {
  const { t } = useTranslation()
  const tools = useWatch({ control: form.control, name: "tools" })
  const checked = tools.includes(PRESENTATION_TOOL)
  // Araçlar kutucuklarıyla aynı alan (`tools`); tek kayıtlı alan, değer yazımıyla
  const toggle = (on: boolean) =>
    form.setValue("tools", on ? [...tools, PRESENTATION_TOOL] : tools.filter((v) => v !== PRESENTATION_TOOL), {
      shouldDirty: true,
      shouldValidate: form.formState.isSubmitted,
    })
  return (
    <CapabilityToggle
      id="wz-presentation"
      icon={PresentationIcon}
      title={t("Sunum hazırla")}
      summary={t("İstenen sunumu kurum şablonuyla .pptx olarak üretir.")}
      detail={t(
        "Asistan sunumun slaytlarını planlar; sunum kurumun varsayılan şablonuyla, PowerPoint'te düzenlenebilir grafiklerle .pptx olarak üretilir ve sohbette indirilir. Varsayımlarını cevapta yazar."
      )}
      checked={checked}
      onChange={toggle}
      disabled={!installed && !checked}
    >
      {installed ? (
        <p className="border-t pt-3 text-label text-muted-foreground">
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
    </CapabilityToggle>
  )
}
