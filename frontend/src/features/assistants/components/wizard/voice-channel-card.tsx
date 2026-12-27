/** Ses kanalı kartı (SES S6, ADR-089): asistanla sesli görüşme — ses, karşılama, araya girme, sessizlik, süre, insana
 * aktarma, kalite kontrol listesi (S6b), seste düşünme (RE). Görüşmede asistan işlem yapmaz (yazma araçları bu kanalda kapalı); görüşmenin
 * yazısı denetim için saklanır. */
import { Controller, useWatch } from "react-hook-form"
import { AudioLinesIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { NativeSelect } from "@/components/ui/native-select"
import { Switch } from "@/components/ui/switch"
import { Textarea } from "@/components/ui/textarea"
import { useAssistantVoices } from "@/features/assistants/hooks/use-assistants"
import { CapabilityToggle } from "@/features/assistants/components/wizard/wizard-parts"
import { VoiceReasoningField } from "@/features/assistants/components/wizard/reasoning-field"
import type { Form } from "@/features/assistants/components/wizard/wizard-parts"
import { callVoiceChoices, hasCallVoices } from "@/lib/voices/choices"
import { CHECKLIST_MAX } from "@/features/assistants/schemas"

export function VoiceChannelCard({ form }: { form: Form }) {
  const { t } = useTranslation()
  const enabled = useWatch({ control: form.control, name: "voice.enabled" })
  const filler = useWatch({ control: form.control, name: "voice.filler" })
  const voices = useAssistantVoices(enabled)
  const errors = form.formState.errors.voice
  const list = voices.data ?? []
  // "Varsayılan" (örneksiz) listede yok; Duru her zaman (GSS Kabul 4)
  const choices = callVoiceChoices(list)
  return (
    <Controller
      control={form.control}
      name="voice.enabled"
      render={({ field }) => (
        <CapabilityToggle
          id="wz-voice"
          icon={AudioLinesIcon}
          tone="voice"
          className="gap-3"
          title={t("Ses kanalı")}
          summary={t("Kullanıcı asistanla sesli konuşur.")}
          detail={t(
            "Kullanıcı asistanla sesli konuşur: söylediği yazıya dökülür, cevap seslendirilir. Görüşmede asistan işlem yapmaz (kayıt açma, gönderme yok); kısa ve konuşma diliyle cevap verir."
          )}
          checked={field.value}
          onChange={field.onChange}
        >
          {enabled && (
            <div className="flex flex-col gap-3 border-t pt-3">
              <div className="grid gap-3 sm:grid-cols-2">
                <div className="flex flex-col gap-1.5">
                  <Label htmlFor="wz-voice-voice">{t("Ses")}</Label>
                  <NativeSelect id="wz-voice-voice" {...form.register("voice.voice")}>
                    {choices.map((v) => (
                      <option key={v.id} value={v.id}>
                        {v.kind === "clone" ? t("{{name}} (kurum sesi)", { name: v.name }) : v.name}
                      </option>
                    ))}
                  </NativeSelect>
                  {voices.isSuccess && !hasCallVoices(list) && (
                    <p className="text-label text-muted-foreground">
                      {t("Ses modelleri bu kurulumda kapalı; ayar saklanır, açılınca kullanılır.")}
                    </p>
                  )}
                </div>
                <Controller
                  control={form.control}
                  name="voice.interruptions"
                  render={({ field }) => (
                    <div className="flex items-center justify-between gap-3 sm:pt-6">
                      <label htmlFor="wz-voice-interruptions" className="text-sm">
                        {t("Kullanıcı söze girince asistan sussun")}
                      </label>
                      <Switch id="wz-voice-interruptions" checked={field.value} onCheckedChange={field.onChange} />
                    </div>
                  )}
                />
              </div>
              <VoiceReasoningField form={form} />
              <div className="flex flex-col gap-1.5">
                <Label htmlFor="wz-voice-greeting">{t("Karşılama cümlesi (isteğe bağlı)")}</Label>
                <Input
                  id="wz-voice-greeting"
                  maxLength={300}
                  placeholder={t("ör. Merhaba, ben Fabreon asistanı. Size nasıl yardımcı olabilirim?")}
                  {...form.register("voice.greeting")}
                />
                <p className="text-label text-muted-foreground">
                  {t(
                    "Görüşmenin yazısı denetim için saklanır (ses saklanmaz). Karşılamada bunu söylemen önerilir, ör. “Görüşmemiz kalite ve denetim amacıyla yazıya dökülerek kaydedilmektedir.”"
                  )}
                </p>
              </div>
              <div className="grid gap-3 sm:grid-cols-2">
                <div className="flex flex-col gap-1.5">
                  <Label htmlFor="wz-voice-silence">{t("Sessizlik süresi (sn)")}</Label>
                  <Input
                    id="wz-voice-silence"
                    type="number"
                    inputMode="numeric"
                    aria-invalid={!!errors?.silence_s}
                    {...form.register("voice.silence_s", { valueAsNumber: true })}
                  />
                  {errors?.silence_s?.message && (
                    <p className="text-label text-destructive">{t(errors.silence_s.message)}</p>
                  )}
                </div>
                <div className="flex flex-col gap-1.5">
                  <Label htmlFor="wz-voice-max">{t("En uzun görüşme (dk)")}</Label>
                  <Input
                    id="wz-voice-max"
                    type="number"
                    inputMode="numeric"
                    aria-invalid={!!errors?.max_minutes}
                    {...form.register("voice.max_minutes", { valueAsNumber: true })}
                  />
                  {errors?.max_minutes?.message && (
                    <p className="text-label text-destructive">{t(errors.max_minutes.message)}</p>
                  )}
                </div>
              </div>
              <div className="flex flex-col gap-3 rounded-md border p-3">
                <Controller
                  control={form.control}
                  name="voice.filler"
                  render={({ field }) => (
                    <div className="flex items-start justify-between gap-3">
                      <label htmlFor="wz-voice-filler" className="flex flex-col gap-0.5 text-sm">
                        {t("Beklerken ara cümle söyle")}
                        <span className="text-label text-muted-foreground">
                          {t(
                            "Belgelere ya da bir sisteme bakarken, cevap gecikince “Hemen bakıyorum.” gibi kısa bir cümle."
                          )}
                        </span>
                      </label>
                      <Switch id="wz-voice-filler" checked={field.value} onCheckedChange={field.onChange} />
                    </div>
                  )}
                />
                {filler && (
                  <div className="flex flex-col gap-1.5 sm:max-w-[50%]">
                    <Label htmlFor="wz-voice-filler-after">{t("Ara cümle gecikmesi (sn)")}</Label>
                    <Input
                      id="wz-voice-filler-after"
                      type="number"
                      inputMode="decimal"
                      step={0.5}
                      min={0}
                      max={10}
                      aria-invalid={!!errors?.filler_after_s}
                      aria-describedby="wz-voice-filler-after-hint"
                      {...form.register("voice.filler_after_s", { valueAsNumber: true })}
                    />
                    {errors?.filler_after_s?.message ? (
                      <p className="text-label text-destructive">{t(errors.filler_after_s.message)}</p>
                    ) : (
                      <p id="wz-voice-filler-after-hint" className="text-label text-muted-foreground">
                        {t("Araç başladıktan sonra bu süre içinde cevap gelmezse söylenir; hızlı cevapta duyulmaz.")}
                      </p>
                    )}
                  </div>
                )}
                <Controller
                  control={form.control}
                  name="voice.silence_check"
                  render={({ field }) => (
                    <div className="flex items-start justify-between gap-3">
                      <label htmlFor="wz-voice-silence-check" className="flex flex-col gap-0.5 text-sm">
                        {t("Sessizlikte sor")}
                        <span className="text-label text-muted-foreground">
                          {t(
                            "Kullanıcı sessiz kalınca önce “Orada mısınız?” diye sorar, sessizlik sürerse vedalaşıp kapatır. Kapalıysa doğrudan kapanır."
                          )}
                        </span>
                      </label>
                      <Switch id="wz-voice-silence-check" checked={field.value} onCheckedChange={field.onChange} />
                    </div>
                  )}
                />
                <p className="text-label text-muted-foreground">
                  {t("Cümleler kurumun bekleme ifadelerinden gelir: Ayarlar › Asistanlar › Bekleme ifadeleri.")}
                </p>
              </div>
              <div className="flex flex-col gap-1.5">
                <Label htmlFor="wz-voice-handoff">{t("İnsana aktarma cümlesi (isteğe bağlı)")}</Label>
                <Input
                  id="wz-voice-handoff"
                  maxLength={300}
                  placeholder={t("ör. Sizi bir temsilcimize aktarıyorum, lütfen hatta kalın.")}
                  {...form.register("voice.handoff")}
                />
                <p className="text-label text-muted-foreground">
                  {t("Kullanıcı insanla görüşmek isterse söylenir; santrale aktarma telefon kanalıyla gelecek.")}
                </p>
              </div>
              <div className="flex flex-col gap-1.5">
                <Label htmlFor="wz-voice-checklist">{t("Kalite kontrol listesi (isteğe bağlı)")}</Label>
                <Textarea
                  id="wz-voice-checklist"
                  rows={3}
                  aria-invalid={!!errors?.checklist}
                  aria-describedby="wz-voice-checklist-help"
                  placeholder={t("ör. Kullanıcının adı soruldu mu?\nYasak ifade kullanıldı mı?")}
                  {...form.register("voice.checklist")}
                />
                {errors?.checklist?.message ? (
                  <p className="text-label text-destructive">{t(errors.checklist.message)}</p>
                ) : (
                  <p id="wz-voice-checklist-help" className="text-label text-muted-foreground">
                    {t(
                      "Satır başına bir madde, en çok {{max}}. Görüşme bitince her madde için uydu / uymadı / geçersiz ve kanıt cümlesi çıkarılır; Analitik › Sesli görüşmeler'de görünür.",
                      { max: CHECKLIST_MAX }
                    )}
                  </p>
                )}
              </div>
            </div>
          )}
        </CapabilityToggle>
      )}
    />
  )
}
