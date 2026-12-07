/** Sihirbaz adımları: davranış (model, talimat, biçim) ve koruma bilgisi. */
import type { ReactNode } from "react"
import { Controller, useWatch } from "react-hook-form"
import { useTranslation } from "react-i18next"
import { FormField } from "@/components/shared/form-field"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { Textarea } from "@/components/ui/textarea"
import { distinctModels } from "@/lib/models/distinct"
import { useAvailableModels, useModelLabel } from "@/lib/models/hooks"
import { formatNumber } from "@/lib/format"
import type { Template } from "../../types"
import { KEEP_PCT } from "@/features/assistants/schemas"
import { optionalNumber } from "@/features/assistants/wizard-values"
import { SamplingCard } from "@/features/assistants/components/wizard/sampling-card"
import { StepHead, ToggleCard } from "@/features/assistants/components/wizard/wizard-parts"
import type { Form } from "@/features/assistants/components/wizard/wizard-parts"

/** Kod çalıştıran asistan için önerilen en az araç turu. */
const CODE_EXEC_TURNS = 16

export function StepBehavior({ form, templates }: { form: Form; templates: Template[] }) {
  const { errors } = form.formState
  const model = useWatch({ control: form.control, name: "model" })
  const temperature = useWatch({ control: form.control, name: "temperature" })
  const turns = useWatch({ control: form.control, name: "max_tool_calls" })
  const codeExec = useWatch({ control: form.control, name: "code_exec" })
  const slug = useWatch({ control: form.control, name: "template_slug" })
  const legacyTaskMemory = useWatch({ control: form.control, name: "task_memory" })
  const template = templates.find((x) => x.slug === slug)
  const { t } = useTranslation()
  const availableModels = useAvailableModels()
  const modelLabel = useModelLabel()
  return (
    <>
      <StepHead
        title={t("Davranış")}
        body={t("Model, yaratıcılık ve talimat. Talimat asistanın temel kurallarıdır.")}
      />
      <div className="grid gap-5 sm:grid-cols-2">
        <FormField
          id="wz-model"
          label={t("Model")}
          error={errors.model?.message}
          help={(() => {
            const m = availableModels.find((x) => x.role === model)
            return m && t("Bağlam: {{value}} token", { value: formatNumber(m.context) })
          })()}
        >
          {(aria) => (
            <NativeSelect id="wz-model" {...aria} {...form.register("model")}>
              {(availableModels.length
                ? distinctModels(availableModels, model)
                : [{ role: model, name: modelLabel(model) }]
              ).map((m) => (
                <NativeSelectOption key={m.role} value={m.role}>
                  {m.name}
                </NativeSelectOption>
              ))}
            </NativeSelect>
          )}
        </FormField>
        <FormField
          id="wz-format"
          label={t("Çıktı biçimi")}
          error={errors.output_format?.message}
          help={t("Markdown: başlık, madde, tablo.")}
        >
          {(aria) => (
            <NativeSelect id="wz-format" {...aria} {...form.register("output_format")}>
              <NativeSelectOption value="markdown">{t("Biçimli (markdown)")}</NativeSelectOption>
              <NativeSelectOption value="text">{t("Düz metin")}</NativeSelectOption>
            </NativeSelect>
          )}
        </FormField>
      </div>
      <div className="flex flex-col gap-2">
        <label htmlFor="wz-temp" className="flex items-center justify-between text-sm font-medium">
          {t("Yaratıcılık (temperature)")}
          <span className="font-mono text-xs text-muted-foreground tabular-nums">{temperature.toFixed(1)}</span>
        </label>
        <input
          id="wz-temp"
          type="range"
          min={0}
          max={1}
          step={0.1}
          className="w-full accent-[var(--primary)]"
          {...form.register("temperature", { valueAsNumber: true })}
        />
        <div className="flex justify-between text-xs text-muted-foreground">
          <span>{t("Tutarlı — doküman sorularında önerilen")}</span>
          <span>{t("Yaratıcı")}</span>
        </div>
        <SamplingCard form={form} />
        <FormField
          id="wz-turns"
          label={t("Araç turu sınırı")}
          error={errors.max_tool_calls?.message}
          help={
            codeExec && turns < CODE_EXEC_TURNS
              ? t("Kod çalıştıran asistanda en az {{min}} önerilir (dosya okuma, hesap, grafik, rapor ayrı turlar).", {
                  min: CODE_EXEC_TURNS,
                })
              : t("Bir cevapta en çok kaç araç adımı (arama, kod, bağlı sistem). Kurumun sınırını aşamaz.")
          }
        >
          {(aria) => (
            <Input
              id="wz-turns"
              type="number"
              inputMode="numeric"
              min={1}
              max={64}
              className="w-28 tabular-nums"
              {...aria}
              {...form.register("max_tool_calls", { valueAsNumber: true })}
            />
          )}
        </FormField>
        <FormField
          id="wz-keep"
          label={t("Özetten sonra aynen kalan kısım (%)")}
          error={errors.context_keep_pct?.message}
          help={t(
            "Uzun konuşmada eski kısım özetlenir; özet eşiğinin bu yüzdesi kadar son kısım aynen kalır. Boşsa kurumun ayarı."
          )}
        >
          {(aria) => (
            <Input
              id="wz-keep"
              type="number"
              inputMode="numeric"
              min={KEEP_PCT.min}
              max={KEEP_PCT.max}
              placeholder={t("Kurum ayarı")}
              className="w-28 tabular-nums"
              {...aria}
              {...form.register("context_keep_pct", { setValueAs: optionalNumber })}
            />
          )}
        </FormField>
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
      </div>
      <FormField
        id="wz-prompt"
        label={t("Talimat (sistem promptu)")}
        error={errors.system_prompt?.message}
        help={t("Kaynak gösterme ve uydurmama kurallarını silme; skill'ler bunun sonuna eklenir.")}
      >
        {(aria) => (
          <Textarea
            id="wz-prompt"
            rows={12}
            className="font-mono text-label"
            {...aria}
            {...form.register("system_prompt")}
          />
        )}
      </FormField>
      {template && (
        <Button
          type="button"
          variant="link"
          size="sm"
          className="h-auto w-fit px-0"
          onClick={() => form.setValue("system_prompt", template.definition.system_prompt, { shouldDirty: true })}
        >
          {t("Şablondaki talimata dön")}
        </Button>
      )}
    </>
  )
}
export function StepGuard({ guard }: { guard?: ReactNode }) {
  const { t } = useTranslation()
  return (
    <>
      <StepHead title={t("Koruma")} body={t("Kişisel verilerin modele ulaşmadan maskelenmesi (KVKK).")} />
      {guard ?? (
        <p className="text-sm text-muted-foreground">
          {t("Koruma kuralları kurum genelinde, Koruma kuralları ekranından yönetilir.")}
        </p>
      )}
    </>
  )
}
