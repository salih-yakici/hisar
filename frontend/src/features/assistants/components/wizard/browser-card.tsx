/** Web tarayıcısı kartı (TA, ADR-078): kurumun izin listesindeki sitelerde gezinme, okuma, onaylı form doldurma. */
import { Link } from "@tanstack/react-router"
import { Controller, useWatch } from "react-hook-form"
import { GlobeIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { Switch } from "@/components/ui/switch"
import type { Form } from "@/features/assistants/components/wizard/wizard-parts"
import { InlineError } from "@/components/shared/inline-error"

/** `noDomains`: kurumun izin listesi boş (rota okur; liste yalnızca yöneticiye açık, bilinmiyorsa uyarı yok). */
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
        <div className="flex flex-col gap-2 rounded-lg border p-4">
          <div className="flex items-start justify-between gap-4">
            <div className="flex min-w-0 items-start gap-3">
              <span className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
                <GlobeIcon aria-hidden className="size-4" />
              </span>
              <div className="flex min-w-0 flex-col gap-1">
                <label htmlFor="wz-browser" className="text-sm font-medium">
                  {t("Web tarayıcısı")}
                </label>
                <p id="wz-browser-description" className="text-label break-words text-muted-foreground">
                  {t(
                    "Asistan kurumunun izin verdiği sitelerde sayfa açar, okur ve form doldurur. Tıklama, yazma ve form gönderme her seferinde onayına düşer. Tarayıcı yalıtılmış ortamda çalışır; giriş gerektiren siteler bu sürümde yok."
                  )}
                </p>
              </div>
            </div>
            <Switch
              id="wz-browser"
              aria-describedby="wz-browser-description"
              checked={field.value}
              onCheckedChange={field.onChange}
              disabled={!available}
            />
          </div>
          {enabled && (
            <Controller
              control={form.control}
              name="browser_read_only"
              render={({ field: readOnly }) => (
                <div className="flex items-start justify-between gap-4 border-t pt-3">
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
        </div>
      )}
    />
  )
}
