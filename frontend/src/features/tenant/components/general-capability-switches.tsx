/** Genel sohbet yetenek anahtarları (GY, ADR-037 eki): her biri kurum anahtarı. Web araması açıkken yurt dışı
 * aktarım notu; belge ya da dosya da açıksa içerik uyarısı (security koşul 5); kurumda web araması kapalıysa not.
 * Sunum (GY 9c): kurulumda ya da kurumda (`presentations_allowed`) kapalıysa not; kapalıyken kod çalıştırma açıksa
 * kodla dosya üretiminin bu anahtarla kapanmadığı yazılır (kayıt §23). Sesli görüşme açıkken görüşme sesi seçicisi (GSS);
 * kapalıyken gizli, seçim formda saklanır. */
import { useId } from "react"
import { Link } from "@tanstack/react-router"
import { Controller, useWatch, type UseFormReturn } from "react-hook-form"
import { useTranslation } from "react-i18next"

import { Label } from "@/components/ui/label"
import { Switch } from "@/components/ui/switch"
import { k } from "@/lib/i18n"
import { useTenantLimits } from "@/lib/tenant-limits/hooks"
import { useWebSearchSettings } from "@/lib/web-search/hooks"
import { TRANSFER_NOTE } from "@/lib/web-search/transfer-note"
import type { GeneralAssistantFormValues, GeneralCapability } from "../schemas"
import { GeneralVoiceField } from "./general-voice-field"

const CAPABILITIES: readonly { key: GeneralCapability; title: string; detail: string }[] = [
  {
    key: "code_exec",
    title: k("Kod çalıştırma"),
    detail: k(
      "Tabloları ve eklenen dosyaları kodla işler, ürettiği dosyayı indirmeye sunar. Çalışma alanı konuşma boyunca korunur; internete çıkmaz."
    ),
  },
  {
    key: "file_upload",
    title: k("Dosya ekleme"),
    detail: k(
      "Çalışan sohbete dosya ekleyebilir. Kapalıyken ek düğmesi görünmez; konuşmanın önceki ekleri de asistana gitmez."
    ),
  },
  {
    key: "documents",
    title: k("Belge araması"),
    detail: k("Aşağıda seçilen koleksiyonlarda arar; her çalışan yalnızca kendi gruplarının görebildiğini bulur."),
  },
  {
    key: "user_memory",
    title: k("Kişisel bellek"),
    detail: k(
      "Çalışan Belleğim'den açarsa genel asistan onun tercihlerini hatırlar. Herkes için kapalı başlar; notları yalnızca çalışan görür."
    ),
  },
  {
    key: "plan_mode_allowed",
    title: k("Planlama"),
    detail: k(
      "Çok adımlı işlerde gerektiğinde plan çıkarır ve adım adım yürütür. Kapalıyken genel asistan plan yapmaz."
    ),
  },
  {
    key: "web_search",
    title: k("İnternette arama"),
    detail: k("Kurum belgelerinde olmayan güncel bilgiyi internette arar; cevapta kullandığı adresi yazar."),
  },
  {
    key: "charts",
    title: k("Grafik"),
    detail: k("Sayısal karşılaştırmayı, dağılımı ya da zaman içindeki değişimi cevapta grafikle gösterir."),
  },
  {
    key: "presentations",
    title: k("Sunum"),
    detail: k("İstenen sunumu kurum şablonuyla .pptx olarak hazırlar; çalışan sohbette indirir."),
  },
  {
    key: "voice_call",
    title: k("Sesli görüşme"),
    detail: k(
      "Çalışan genel sohbette asistanla sesli görüşür (ses izni olanlar). Sesli görüşme belge araması ve öteki yetenek anahtarları olmadan çalışır; konuşmanın yazısı denetim için saklanır, ses saklanmaz."
    ),
  },
]

export function GeneralCapabilitySwitches({
  form,
  disabled,
  webSearchInstalled,
  presentationsInstalled,
  canManagePresentations,
  savedVoice,
  voiceAvailable,
  canListen,
}: {
  form: UseFormReturn<GeneralAssistantFormValues>
  disabled: boolean
  /** Kayıtlı görüşme sesi ve kullanılabilirliği (`GeneralAssistantOut.voice` / `voice_available`, GSS) */
  savedVoice: string | null
  voiceAvailable: boolean | null | undefined
  /** Ses seçicide "Dinle" (`voice.use`) */
  canListen: boolean
  /** İnternette arama bu kurulumda açık mı (`/auth/me` features.web_search; rota verir) */
  webSearchInstalled: boolean
  /** Sunum motoru bu kurulumda açık mı (`/auth/me` features.presentations; rota verir) */
  presentationsInstalled: boolean
  /** Kurumun sunum anahtarını değiştirebilir mi (`docgen.templates.manage`): Ayarlar bağlantısı yalnızca ona */
  canManagePresentations: boolean
}) {
  const { t } = useTranslation()
  const id = useId()
  const [web, documents, files, slides, code, voiceCall] = useWatch({
    control: form.control,
    name: ["web_search", "documents", "file_upload", "presentations", "code_exec", "voice_call"],
  })
  // Kurumun web araması ayarı yalnızca kurulumda açıkken okunur; okunamazsa not yok (yetki backend'de)
  const tenantWeb = useWebSearchSettings(webSearchInstalled && web)
  const tenantWebOff = webSearchInstalled && tenantWeb.isSuccess && !tenantWeb.data.allowed
  // Kurumun sunum anahtarı `/tenants/me` kısıtlarından; yüklenene kadar önerilen varsayılan (açık), not yok
  const limits = useTenantLimits()
  const tenantSlidesOff = presentationsInstalled && !limits.presentations_allowed
  return (
    <fieldset className="flex flex-col">
      <legend className="mb-1 text-sm font-medium">{t("Genel sohbette neler yapabilir")}</legend>
      <ul className="flex flex-col divide-y rounded-md border">
        {CAPABILITIES.map((c) => (
          <li key={c.key} className="flex flex-col gap-2 px-3 py-3">
            <div className="flex items-start justify-between gap-4">
              <div className="flex min-w-0 flex-col gap-0.5">
                <Label htmlFor={`${id}-${c.key}`}>{t(c.title)}</Label>
                <p id={`${id}-${c.key}-help`} className="text-label text-muted-foreground">
                  {t(c.detail)}
                </p>
              </div>
              <Controller
                control={form.control}
                name={c.key}
                render={({ field }) => (
                  <Switch
                    id={`${id}-${c.key}`}
                    aria-describedby={`${id}-${c.key}-help`}
                    checked={field.value}
                    onCheckedChange={field.onChange}
                    onBlur={field.onBlur}
                    disabled={disabled}
                    className="mt-0.5 shrink-0"
                  />
                )}
              />
            </div>
            {c.key === "web_search" && web && (
              <div className="flex flex-col gap-2 border-t pt-2 text-label break-words">
                <p className="text-muted-foreground">{t(TRANSFER_NOTE)}</p>
                {(documents || files) && (
                  <p className="font-medium text-warning">
                    {t(
                      "Belge araması ya da dosya ekleme de açık: belge ve dosya içeriğinden parçalar internet arama sorgusuna girebilir ve yurt dışına gidebilir."
                    )}
                  </p>
                )}
                {!webSearchInstalled && (
                  <p className="text-muted-foreground">
                    {t("İnternette arama bu kurulumda henüz kapalı. Ayar saklanır; açılınca genel asistan arar.")}
                  </p>
                )}
                {tenantWebOff && (
                  <p className="text-warning">
                    {t("Kurumunda internette arama kapalı; açılana kadar genel asistan aramaz.")}{" "}
                    <Link to="/guardrails" hash="web-search" className="underline underline-offset-2">
                      {t("Koruma › İnternette arama")}
                    </Link>
                  </p>
                )}
              </div>
            )}
            {c.key === "presentations" && (
              <PresentationsNotes
                on={slides}
                codeOn={code}
                installed={presentationsInstalled}
                tenantOff={tenantSlidesOff}
                canManage={canManagePresentations}
              />
            )}
            {c.key === "voice_call" && voiceCall && (
              <GeneralVoiceField
                form={form}
                disabled={disabled}
                savedVoice={savedVoice}
                available={voiceAvailable}
                canListen={canListen}
              />
            )}
          </li>
        ))}
      </ul>
    </fieldset>
  )
}

/** Sunum satırının notları: açıkken kurulum ya da kurum kapalıysa neden çalışmayacağı; kapalıyken kod çalıştırma
 * açıksa kodla üretilen dosyanın bu anahtarla kapanmadığı. */
function PresentationsNotes({
  on,
  codeOn,
  installed,
  tenantOff,
  canManage,
}: {
  on: boolean
  codeOn: boolean
  installed: boolean
  tenantOff: boolean
  canManage: boolean
}) {
  const { t } = useTranslation()
  if (!on)
    return codeOn ? (
      <p className="border-t pt-2 text-label break-words text-muted-foreground">
        {t(
          "Kod çalıştırma açık: genel asistan kodla dosya (.pptx dahil) üretebilir; onu Kod çalıştırma anahtarı kapatır."
        )}
      </p>
    ) : null
  if (!installed)
    return (
      <p className="border-t pt-2 text-label break-words text-muted-foreground">
        {t("Sunum hazırlama bu kurulumda henüz kapalı. Ayar saklanır; açılınca genel asistan sunum hazırlar.")}
      </p>
    )
  if (!tenantOff) return null
  return (
    <p className="border-t pt-2 text-label break-words text-warning">
      {canManage ? (
        <>
          {t("Kurumunda sunum hazırlama kapalı; açılana kadar genel asistan sunum hazırlamaz.")}{" "}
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
        t("Kurumunda sunum hazırlama kapalı; kurum yöneticisi açınca genel asistan sunum hazırlar.")
      )}
    </p>
  )
}
