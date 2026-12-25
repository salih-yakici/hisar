/** Web tarayıcısı kartı (TA, ADR-078): kurumun izin listesindeki sitelerde gezinme, okuma, onaylı form doldurma. */
import { Link } from "@tanstack/react-router"
import { Controller, useWatch } from "react-hook-form"
import { useTranslation } from "react-i18next"
import { StatusBadge } from "@/components/shared/status-badge"
import { Switch } from "@/components/ui/switch"
import { PanelTopIcon } from "lucide-react"
import { ToolRow } from "@/features/assistants/components/wizard/tool-row"
import type { Form } from "@/features/assistants/components/wizard/wizard-parts"
import { InlineError } from "@/components/shared/inline-error"

/** `noDomains`: kurumun izin listesi boş (rota okur; liste yalnızca yöneticiye açık, bilinmiyorsa uyarı yok).
 * Yetenekler › Araçlar › İnternet'te tek satır (ATA); kurulumda kapalıyken pasif, rozet ve nedeni altında. */
export function BrowserCard({
  form,
  available = false,
  noDomains = false,
}: {
  form: Form
  available?: boolean
  noDomains?: boolean
}) {
  const { t } = useTranslation()
  const enabled = useWatch({ control: form.control, name: "browser" })
  return (
    <Controller
      control={form.control}
      name="browser"
      render={({ field }) => (
        <ToolRow
          icon={PanelTopIcon}
          id="wz-browser"
          title={t("Web tarayıcısı")}
          help={t("İzin verilen sitelerde sayfa açar ve okur; işlem yapmadan önce onay ister.")}
          detail={t(
            "Asistan kurumunun izin verdiği sitelerde sayfa açar, okur ve form doldurur. Tıklama, yazma ve form gönderme her seferinde onayına düşer. Tarayıcı yalıtılmış ortamda çalışır; giriş gerektiren siteler bu sürümde yok."
          )}
          checked={field.value}
          onChange={field.onChange}
          disabled={!available}
          badges={!available && <StatusBadge tone="neutral">{t("Kurulumda kapalı")}</StatusBadge>}
        >
          {enabled && (
            <Controller
              control={form.control}
              name="browser_read_only"
              render={({ field: readOnly }) => (
                <div className="flex items-start justify-between gap-4 border-t pt-2">
                  <div className="flex min-w-0 flex-col gap-1">
                    <label htmlFor="wz-browser-read-only" className="text-sm font-medium">
                      {t("Tarayıcıda yalnızca okuma")}
                    </label>
                    <p id="wz-browser-read-only-description" className="text-label break-words text-muted-foreground">
                      {t(
                        "Asistan adres açar ve sayfayı okur; tıklayamaz, yazamaz, form dolduramaz. Onay kartı çıkmaz."
                      )}
                    </p>
                  </div>
                  <Switch
                    id="wz-browser-read-only"
                    aria-describedby="wz-browser-read-only-description"
                    checked={readOnly.value}
                    onCheckedChange={readOnly.onChange}
                  />
                </div>
              )}
            />
          )}
          {!available && (
            <p className="text-label text-muted-foreground">
              {t("Web tarayıcısı bu kurulumda henüz kapalı. Ayar saklanır; açılınca asistan siteleri kullanabilir.")}
            </p>
          )}
          {available && enabled && noDomains && (
            <InlineError className="text-label text-warning">
              {t("İzin verilen alan adı yok; tarayıcı hiçbir siteyi açamaz.")}{" "}
              <Link to="/guardrails" hash="internet-access" className="underline underline-offset-2">
                {t("Koruma › İnternet erişimi listesine alan adı ekle")}
              </Link>
            </InlineError>
          )}
        </ToolRow>
      )}
    />
  )
}
