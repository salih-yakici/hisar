/** Genel sohbetin görüşme sesi (GSS Kabul 2–3): Sesli görüşme açıkken anahtarın altında. Seçilmemişse Duru; liste
 * `/voice/voices`'tan ("default" yok, Duru her zaman). Uyarı sunucudan (`voice_available === false`), kayıtlı ses
 * değişmeden durdukça; `null` = kurulum seslendiremiyor → "ses modelleri kapalı" notu. Liste okunamazsa (ör. `voice.use`
 * izni yok) seçici yerine bilgi satırı ve tekrar dene; ayarın öteki alanları yine kaydedilir. */
import { useId } from "react"
import { Controller, useWatch, type UseFormReturn } from "react-hook-form"
import { useTranslation } from "react-i18next"

import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { VoicePicker } from "@/components/shared/voice-picker"
import { Button } from "@/components/ui/button"
import { errorMessage } from "@/lib/errors"
import { CALL_VOICE } from "@/lib/voice"
import { callVoiceChoices, hasCallVoices } from "@/lib/voices/choices"
import { useVoiceList } from "@/lib/voices/hooks"
import { useVoicePreview } from "@/lib/voices/use-voice-preview"
import type { GeneralAssistantFormValues } from "../schemas"

export function GeneralVoiceField({
  form,
  disabled,
  savedVoice,
  available,
  canListen,
}: {
  form: UseFormReturn<GeneralAssistantFormValues>
  disabled: boolean
  /** Kayıtlı ses (`GeneralAssistantOut.voice`); uyarı yalnızca seçim bu değerdeyken */
  savedVoice: string | null
  /** `GeneralAssistantOut.voice_available` */
  available: boolean | null | undefined
  /** "Dinle" düğmeleri yalnızca `voice.use` iznine (arayüzde göstermek için; yetki sunucuda) */
  canListen: boolean
}) {
  const { t } = useTranslation()
  const id = useId()
  const voices = useVoiceList()
  const preview = useVoicePreview()
  const voice = useWatch({ control: form.control, name: "voice" })
  const error = form.formState.errors.voice?.message
  const unchanged = voice === savedVoice
  const enginesOff = available === null || (voices.isSuccess && !hasCallVoices(voices.data))
  return (
    <div className="flex flex-col gap-2.5 border-t pt-2.5">
      <div className="flex flex-col gap-0.5">
        <p id={`${id}-label`} className="text-sm font-medium">
          {t("Görüşme sesi")}
        </p>
        <p id={`${id}-help`} className="text-label text-muted-foreground">
          {t("Genel sohbetteki her sesli görüşme bu sesle yapılır.")}
        </p>
      </div>
      {available === false && unchanged && (
        <p
          role="status"
          className="rounded-md border border-warning/35 bg-warning/10 px-2.5 py-2 text-label break-words"
        >
          <span className="font-medium text-warning">
            {t("Seçili ses kullanılamıyor; görüşmede Duru kullanılıyor.")}
          </span>{" "}
          {t(
            "Ses silinmiş, askıya alınmış, geri çekilmiş ya da bir gruba kısıtlanmış olabilir. Başka bir ses seçip kaydet."
          )}
        </p>
      )}
      {enginesOff && (
        <p className="text-label text-muted-foreground">
          {t("Ses modelleri bu kurulumda kapalı; ayar saklanır, açılınca seçili sesle görüşülür.")}
        </p>
      )}
      {voices.isPending ? (
        <LoadingSkeleton rows={2} />
      ) : voices.isError ? (
        <div className="flex flex-wrap items-center gap-3 text-label text-muted-foreground">
          <p className="min-w-0 flex-1 break-words">
            {t("Ses listesi alınamadı: {{reason}} Kayıtlı ses korunur.", { reason: errorMessage(voices.error) })}
          </p>
          <Button type="button" variant="outline" size="sm" onClick={() => void voices.refetch()}>
            {t("Tekrar dene")}
          </Button>
        </div>
      ) : (
        <Controller
          control={form.control}
          name="voice"
          render={({ field }) => (
            <VoicePicker
              voices={callVoiceChoices(voices.data)}
              value={field.value ?? CALL_VOICE}
              onValueChange={field.onChange}
              disabled={disabled}
              invalid={!!error}
              labelledBy={`${id}-label`}
              describedBy={`${id}-help`}
              listen={canListen ? preview : undefined}
            />
          )}
        />
      )}
      {!voices.isError && !enginesOff && (
        <p className="text-label text-muted-foreground">
          {t(
            "Yeni kurum sesi Ses › Ses kütüphanesi'nden eklenir; onaylı ve gruba kısıtlanmamış ses burada seçilebilir."
          )}
        </p>
      )}
      {error && <p className="text-xs text-destructive">{t(error)}</p>}
    </div>
  )
}
