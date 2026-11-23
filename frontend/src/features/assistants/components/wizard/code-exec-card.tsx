/** Kod çalıştırma kartı ve sandbox ağı anahtarı (ADR-042, ADR-053). */
import { Controller, useWatch } from "react-hook-form"
import { TerminalIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { Switch } from "@/components/ui/switch"
import { useSkills } from "@/features/assistants/hooks/use-assistants"
import type { Form } from "@/features/assistants/components/wizard/wizard-parts"
import { InlineError } from "@/components/shared/inline-error"

/** Kod çalıştırma (ADR-042): sandbox'ta Python / bash, dosya üretimi; ağsız ve yalıtılmış. */
export function CodeExecCard({ form, available = true }: { form: Form; available?: boolean }) {
  const { t } = useTranslation()
  const skills = useSkills()
  const chosen = useWatch({ control: form.control, name: "skills" })
  const enabled = useWatch({ control: form.control, name: "code_exec" })
  const scripted = (skills.data ?? []).filter(
    (s) => chosen.includes(s.slug) && s.files.some((f) => /\.(py|sh|js|ts)$/.test(f))
  )
  return (
    <Controller
      control={form.control}
      name="code_exec"
      render={({ field }) => (
        <div className="flex flex-col gap-2 rounded-lg border p-4">
          <div className="flex items-start justify-between gap-4">
            <div className="flex min-w-0 items-start gap-3">
              <span className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
                <TerminalIcon aria-hidden className="size-4" />
              </span>
              <div className="flex min-w-0 flex-col gap-1">
                <label htmlFor="wz-code" className="text-sm font-medium">
                  {t("Kod çalıştırma (sandbox)")}
                </label>
                <p id="wz-code-description" className="text-label break-words text-muted-foreground">
                  {t(
                    "Asistan hesap ve veri işlemeyi kodla yapar; eklenen Excel / CSV dosyalarını işler, Excel, PDF ve grafik üretip indirme olarak verir. Kod yalıtılmış, ağsız bir ortamda çalışır; veri binadan çıkmaz. Portal sohbetinde, önizlemede, API'de ve gömülü pencerede çalışır."
                  )}
                </p>
              </div>
            </div>
            <Switch
              id="wz-code"
              aria-describedby="wz-code-description"
              checked={field.value}
              onCheckedChange={field.onChange}
              disabled={!available}
            />
          </div>
          {!available && (
            <p className="text-label text-muted-foreground">
              {t(
                "Kod çalıştırma bu kurulumda henüz kapalı (yalıtım doğrulaması bekleniyor). Ayar saklanır; açılınca asistan kod çalıştırabilir."
              )}
            </p>
          )}
          {available && enabled && <NetworkSwitch form={form} />}
          {!enabled && scripted.length > 0 && (
            <InlineError className="text-label text-warning">
              {t("Seçili skill betik içeriyor ({{names}}); betiklerin çalışması için kod çalıştırmayı aç.", {
                names: scripted.map((s) => s.name).join(", "),
              })}
            </InlineError>
          )}
        </div>
      )}
    />
  )
}
/** Sandbox ağ çıkışı (ADR-053): kurumun izin listesindeki alanlara HTTPS; liste Koruma sayfasında. */
function NetworkSwitch({ form }: { form: Form }) {
  const { t } = useTranslation()
  return (
    <Controller
      control={form.control}
      name="code_network"
      render={({ field }) => (
        <div className="mt-1 flex items-start justify-between gap-4 border-t pt-3">
          <div className="flex min-w-0 flex-col gap-1">
            <label htmlFor="wz-code-network" className="text-sm font-medium">
              {t("İnternete çıkabilir")}
            </label>
            <p id="wz-code-network-description" className="text-label break-words text-muted-foreground">
              {t(
                "Kod yalnızca kurumunun izin verdiği alan adlarına HTTPS ile bağlanabilir (Ayarlar › Güvenlik › İnternet erişimi). Liste boşsa bu ayar etkisizdir."
              )}
            </p>
          </div>
          <Switch
            id="wz-code-network"
            aria-describedby="wz-code-network-description"
            checked={field.value}
            onCheckedChange={field.onChange}
          />
        </div>
      )}
    />
  )
}
