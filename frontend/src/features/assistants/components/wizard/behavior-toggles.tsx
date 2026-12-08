/** Davranış › Çalışma biçimi: akış, plan, plan onayı, kullanıcı ve asistan belleği, alt görevler (SAS; step-behavior'dan
 * taşındı). */
import { Controller, useWatch } from "react-hook-form"
import { useTranslation } from "react-i18next"
import { ToggleCard } from "@/features/assistants/components/wizard/wizard-parts"
import type { Form } from "@/features/assistants/components/wizard/wizard-parts"

export function BehaviorToggles({ form }: { form: Form }) {
  const legacyTaskMemory = useWatch({ control: form.control, name: "task_memory" })
  const { t } = useTranslation()
  return (
    <>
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
        name="planning"
        render={({ field }) => (
          <ToggleCard
            checked={field.value}
            onChange={field.onChange}
            title={t("Uzun işte plan yap")}
            body={t(
              "Çok adımlı işte önce yapılacaklar listesini yazar ve ilerledikçe işaretler; liste sohbette ve görevde görünür."
            )}
          />
        )}
      />
      <Controller
        control={form.control}
        name="plan_approval"
        render={({ field }) => (
          <ToggleCard
            checked={field.value}
            onChange={field.onChange}
            title={t("Planı önce bana sor")}
            body={t(
              "Asistan ilk planı onaya sunar; onaylamadan işe başlamaz. Otonom görevlerde (kademe 3–4) sorulmaz."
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
      <Controller
        control={form.control}
        name="subtasks"
        render={({ field }) => (
          <ToggleCard
            checked={field.value}
            onChange={field.onChange}
            title={t("İşi alt görevlere böl")}
            body={t(
              "Çok adımlı işte büyük parçaları ayrı alt ajanlara verir; her alt ajan yalnızca skill'inin izin verdiği araçları görür. Bağlı sistemde kayıt açma gibi tek yazma işini asistan kendisi yapar ve her yazma onay kartıyla sorulur (otonom görevlerde kurum kuralına göre). Tarayıcıda yazma alt görevde yapılır."
            )}
          />
        )}
      />
    </>
  )
}
