/** Davranış › Çalışma biçimi (SAS): akış, kullanıcı ve asistan belleği; katlı bölümün seçili sayısı `BEHAVIOR_TOGGLES`
 * ve `useToggleCount`. Plan modu, plan onayı ve iş akışı ayrı bölümde (`plan-settings.tsx`, PY); "İşi alt görevlere
 * böl" Yetenekler › Alt asistanlar'da (ATA K2, `delegates-card.tsx`). */
import { Controller, useWatch } from "react-hook-form"
import { useTranslation } from "react-i18next"
import { ToggleCard } from "@/features/assistants/components/wizard/wizard-parts"
import type { Form } from "@/features/assistants/components/wizard/wizard-parts"

/** Çalışma biçimi katındaki alanlar: hata eşlemesi (kat açılır) ve seçili sayısı. */
export const BEHAVIOR_TOGGLES = ["stream", "user_memory", "assistant_memory"] as const

/** Açık anahtar sayısı; eski tanımlardaki görev belleği asistan belleğini açık gösterir (anahtarla aynı kural). */
export function useToggleCount(form: Form): number {
  const values = useWatch({ control: form.control, name: BEHAVIOR_TOGGLES })
  const legacyTaskMemory = useWatch({ control: form.control, name: "task_memory" })
  return BEHAVIOR_TOGGLES.filter((name, i) => values[i] || (name === "assistant_memory" && legacyTaskMemory)).length
}

export function BehaviorToggles({ form }: { form: Form }) {
  const legacyTaskMemory = useWatch({ control: form.control, name: "task_memory" })
  const { t } = useTranslation()
  return (
    <div className="flex flex-col gap-2">
      <Controller
        control={form.control}
        name="stream"
        render={({ field }) => (
          <ToggleCard
            checked={field.value}
            onChange={field.onChange}
            title={t("Cevabı yazıldıkça göster (akış)")}
            body={t(
              "Açıkken cevap kelime kelime gelir; kapalıysa tamamlanınca tek seferde. API'de stream: true isteyen uygulamalara da uygulanır."
            )}
          />
        )}
      />
      <Controller
        control={form.control}
        name="user_memory"
        render={({ field }) => (
          <ToggleCard
            checked={field.value}
            onChange={field.onChange}
            title={t("Kullanıcı belleği")}
            body={t(
              "Kullanıcının kalıcı tercihlerini sonraki sohbetlerde hatırlar. Kullanıcı Belleğim'den görür, düzeltir, siler."
            )}
          />
        )}
      />
      <Controller
        control={form.control}
        name="assistant_memory"
        render={({ field }) => (
          <ToggleCard
            // Eski tanımlardaki "görev belleği" (ADR-086) bu ayarın parçası: dokunulmazsa olduğu gibi kalır
            checked={field.value || legacyTaskMemory}
            onChange={(on) => {
              field.onChange(on)
              if (!on) form.setValue("task_memory", false, { shouldDirty: true })
            }}
            title={t("Asistan belleği")}
            body={t(
              "Bu asistana özgü bilgiyi herkes için hatırlar; yalnızca asistanı düzenleyebilen kişi onay kartıyla ekler. Görevden çalışınca o görevin önceki koşularındaki notları da hatırlar; notlar görev ayrıntısında görünür ve silinebilir."
            )}
          />
        )}
      />
    </div>
  )
}
