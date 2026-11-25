/** Görev formu (OT O1–O2): ad, yayındaki asistan, talimat, zamanlama kalıbı, kademe (yazma), bildirim, sonuç
 * e-postası (TB3: kurum açtıysa). */
import { useState } from "react"
import { zodResolver } from "@hookform/resolvers/zod"
import { Controller, useForm, useWatch } from "react-hook-form"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"
import { FormField } from "@/components/shared/form-field"
import { Button } from "@/components/ui/button"
import { DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { Switch } from "@/components/ui/switch"
import { Textarea } from "@/components/ui/textarea"
import { applyServerError } from "@/lib/form-errors"
import { k } from "@/lib/i18n"
import { useTenantTimezone } from "@/lib/tenant-limits/hooks"
import type { Task, TaskInput } from "../api"
import { useCreateTask, useTaskTemplates, useTaskAssistants, useTaskLimits, useUpdateTask } from "../hooks"
import { DEFAULT_SCHEDULE, fromCron, toCron } from "../schedule"
import { taskSchema, type TaskFormValues } from "../schemas"
import { InlineError } from "@/components/shared/inline-error"

const WEEKDAYS = ["1", "2", "3", "4", "5", "6", "7"] as const
const LEVELS = [0, 1, 2, 3, 4] as const satisfies readonly TaskFormValues["level"][]
const LEVEL_HELP = {
  0: k("Görev bağlı sistemlere hiç yazmaz."),
  1: k("Yazma işlemleri yapılmaz, öneri olarak geçmişe düşer; “Uygula” ile onaylı çalıştırabilirsin."),
  2: k("Her yazma işlemi senin onay kutuna düşer; onaylamazsan hiçbir şey yazılmaz."),
  3: k("Kurumun “Görevde kendisi yapsın” kuralına uyan yazmaları onaysız yapar; uymayanlar onay kutuna düşer."),
  4: k("Onaylı yazma listesindeki bütün işlemleri onaysız yapar; kurumun Engelle ve Onay iste kuralları geçerli."),
} as const

export function TaskForm({ task, onDone }: { task?: Task; onDone: () => void }) {
  const { t } = useTranslation()
  const assistants = useTaskAssistants()
  const create = useCreateTask()
  const update = useUpdateTask()
  const zone = useTenantTimezone()
  const form = useForm<TaskFormValues>({
    resolver: zodResolver(taskSchema),
    defaultValues: {
      name: task?.name ?? "",
      assistant_id: task?.assistant_id ?? "",
      instructions: task?.instructions ?? "",
      schedule: task ? fromCron(task.cron) : DEFAULT_SCHEDULE,
      notify: task?.notify ?? "failure",
      level: task?.level ?? 0,
      email_result: task?.email_result ?? false,
    },
  })
  const values = useWatch({ control: form.control, compute: (v) => v })
  const { errors } = form.formState
  const schedule = values.schedule
  const limits = useTaskLimits()
  const resultEmailAllowed = limits.data?.limits.find((r) => r.key === "task_result_email")?.value === 1
  const saving = create.isPending || update.isPending
  const templates = useTaskTemplates(!task)
  // Şablonun önerdiği görev metni (GK): yalnızca alan boşken ya da önceki öneri duruyorsa
  const [suggested, setSuggested] = useState("")
  const pickAssistant = (id: string) => {
    if (task) return
    const slug = assistants.data?.find((a) => a.id === id)?.template_slug
    const prompt = templates.data?.find((x) => x.slug === slug)?.task_prompt ?? ""
    const instructions = form.getValues("instructions")
    if (!instructions.trim() || instructions === suggested) {
      form.setValue("instructions", prompt, { shouldDirty: true })
      setSuggested(prompt)
    }
  }
  const dayLabel: Record<(typeof WEEKDAYS)[number], string> = {
    "1": t("Pazartesi"),
    "2": t("Salı"),
    "3": t("Çarşamba"),
    "4": t("Perşembe"),
    "5": t("Cuma"),
    "6": t("Cumartesi"),
    "7": t("Pazar"),
  }

  const submit = form.handleSubmit(async (v) => {
    const body: TaskInput = {
      name: v.name,
      assistant_id: v.assistant_id,
      instructions: v.instructions,
      cron: toCron(v.schedule),
      notify: v.notify,
      level: v.level,
      email_result: v.email_result && resultEmailAllowed,
    }
    try {
      if (task) await update.mutateAsync({ id: task.id, ...body })
      else await create.mutateAsync(body)
    } catch (error) {
      applyServerError(form, error, v.schedule.preset === "custom" ? { task_schedule_invalid: "schedule.cron" } : {}, [
        "name",
        "assistant_id",
        "instructions",
      ])
      return
    }
    toast.success(
      task
        ? t("Görev güncellendi.")
        : t("Görev oluşturuldu. İlk çalışmasını beklemeden “Şimdi çalıştır” ile deneyebilirsin.")
    )
    onDone()
  })

  return (
    <form onSubmit={(e) => void submit(e)} className="flex flex-col gap-4">
      <DialogHeader>
        <DialogTitle>{task ? t("Görevi düzenle") : t("Yeni görev")}</DialogTitle>
        <DialogDescription>
          {t(
            "Asistan bu talimatı zamanında senin hesabın ve yetkinle çalıştırır. Bağlı sistemlere yazıp yazmayacağını kademe belirler."
          )}
        </DialogDescription>
      </DialogHeader>
      <FormField id="task-name" label={t("Görev adı")} error={errors.name?.message}>
        {(aria) => <Input id="task-name" {...aria} maxLength={80} {...form.register("name")} />}
      </FormField>
      <FormField
        id="task-assistant"
        label={t("Asistan")}
        error={errors.assistant_id?.message}
        help={assistants.data?.length === 0 ? t("Yayında asistan yok; önce bir asistanı yayınla.") : undefined}
      >
        {(aria) => (
          <NativeSelect
            id="task-assistant"
            {...aria}
            {...form.register("assistant_id", {
              onChange: (e: { target: { value: string } }) => pickAssistant(e.target.value),
            })}
          >
            <NativeSelectOption value="">{t("Seç…")}</NativeSelectOption>
            {(assistants.data ?? []).map((a) => (
              <NativeSelectOption key={a.id} value={a.id}>
                {a.name}
              </NativeSelectOption>
            ))}
          </NativeSelect>
        )}
      </FormField>
      <FormField
        id="task-instructions"
        label={t("Görevin işi")}
        error={errors.instructions?.message}
        help={t(
          "Her çalışmada asistana gönderilir. Asistanın kendi talimatı, skill'leri ve bilgi tabanı zaten uygulanır; burada bu görevde ne yapacağını yaz (ör. “SCRUM projesindeki açık kartları özetle”)."
        )}
      >
        {(aria) => (
          <Textarea id="task-instructions" {...aria} rows={4} maxLength={4000} {...form.register("instructions")} />
        )}
      </FormField>
      <FormField id="task-time" label={t("Ne zaman çalışsın")} help={t("Saatler Türkiye saatiyle.")}>
        {(aria) => (
          <NativeSelect
            id="task-time"
            {...aria}
            {...form.register("schedule.preset", {
              // Özel kalıba geçerken önceki kalıbın ifadesi başlangıç olur
              onChange: () => !schedule.cron && form.setValue("schedule.cron", toCron(schedule)),
            })}
          >
            <NativeSelectOption value="weekdays">{t("Hafta içi her gün")}</NativeSelectOption>
            <NativeSelectOption value="daily">{t("Her gün")}</NativeSelectOption>
            <NativeSelectOption value="weekly">{t("Haftada bir")}</NativeSelectOption>
            <NativeSelectOption value="hourly">{t("Birkaç saatte bir")}</NativeSelectOption>
            <NativeSelectOption value="custom">{t("Özel (cron)")}</NativeSelectOption>
          </NativeSelect>
        )}
      </FormField>
      <div className="grid gap-4 sm:grid-cols-2">
        {schedule.preset === "weekly" && (
          <FormField id="task-day" label={t("Gün")}>
            {(aria) => (
              <NativeSelect id="task-day" {...aria} {...form.register("schedule.weekday")}>
                {WEEKDAYS.map((d) => (
                  <NativeSelectOption key={d} value={d}>
                    {dayLabel[d]}
                  </NativeSelectOption>
                ))}
              </NativeSelect>
            )}
          </FormField>
        )}
        {(schedule.preset === "daily" || schedule.preset === "weekdays" || schedule.preset === "weekly") && (
          <FormField
            id="task-hour"
            label={t("Saat")}
            help={zone ? t("Kurumun saat diliminde ({{zone}})", { zone }) : undefined}
          >
            {(aria) => <Input id="task-hour" {...aria} type="time" {...form.register("schedule.time")} />}
          </FormField>
        )}
        {schedule.preset === "hourly" && (
          <FormField id="task-interval" label={t("Kaç saatte bir")}>
            {(aria) => (
              <Controller
                control={form.control}
                name="schedule.everyHours"
                render={({ field }) => (
                  <Input
                    id="task-interval"
                    {...aria}
                    type="number"
                    min={1}
                    max={24}
                    ref={field.ref}
                    name={field.name}
                    value={field.value}
                    onBlur={field.onBlur}
                    onChange={(e) => field.onChange(Math.min(24, Math.max(1, Number(e.target.value) || 1)))}
                  />
                )}
              />
            )}
          </FormField>
        )}
      </div>
      {schedule.preset === "custom" && (
        <FormField
          id="task-cron"
          label={t("Cron ifadesi")}
          error={errors.schedule?.cron?.message}
          help={t("5 alan: dakika saat gün ay haftanın-günü (ör. “30 8 * * 1-5”). En sık saatte bir.")}
        >
          {(aria) => (
            <Input
              id="task-cron"
              {...aria}
              className="font-mono text-label"
              spellCheck={false}
              translate="no"
              maxLength={100}
              {...form.register("schedule.cron")}
            />
          )}
        </FormField>
      )}
      <FormField id="task-level" label={t("Yazma")} help={t(LEVEL_HELP[values.level])}>
        {(aria) => (
          <NativeSelect
            id="task-level"
            {...aria}
            value={String(values.level)}
            onChange={(e) => {
              const level = LEVELS.find((l) => String(l) === e.target.value)
              if (level !== undefined) form.setValue("level", level, { shouldDirty: true })
            }}
          >
            <NativeSelectOption value="0">{t("Yalnızca okur")}</NativeSelectOption>
            <NativeSelectOption value="1">{t("Önerir, yazmaz")}</NativeSelectOption>
            <NativeSelectOption value="2">{t("Benim onayımla yazar")}</NativeSelectOption>
            {task?.level === 3 && (
              <NativeSelectOption value="3">{t("Kurallara uyanları kendisi yapar")}</NativeSelectOption>
            )}
            {task?.level === 4 && (
              <NativeSelectOption value="4">{t("Bütün yazmaları kendisi yapar")}</NativeSelectOption>
            )}
          </NativeSelect>
        )}
      </FormField>
      <FormField id="task-notification" label={t("E-posta bildirimi")}>
        {(aria) => (
          <NativeSelect id="task-notification" {...aria} {...form.register("notify")}>
            <NativeSelectOption value="failure">{t("Yalnızca başarısız olursa")}</NativeSelectOption>
            <NativeSelectOption value="always">{t("Her çalışmada")}</NativeSelectOption>
            <NativeSelectOption value="none">{t("Gönderme")}</NativeSelectOption>
          </NativeSelect>
        )}
      </FormField>
      <div className="flex items-start justify-between gap-3">
        <div className="flex min-w-0 flex-col gap-0.5">
          <label htmlFor="task-result-email" className="text-sm font-medium">
            {t("Sonucu e-postayla gönder")}
          </label>
          <p id="task-result-email-description" className="text-label text-muted-foreground">
            {resultEmailAllowed
              ? t(
                  "Tamamlanan çalışmanın cevabı sana e-postayla gelir; kişisel veriler kurumun koruma kurallarıyla maskelenir. Dosyalar portalda kalır."
                )
              : t("Kurumunda kapalı. Kurum sahibi Görev ayarları › E-posta'dan açabilir.")}
          </p>
        </div>
        <Switch
          id="task-result-email"
          aria-describedby="task-result-email-description"
          checked={values.email_result && resultEmailAllowed}
          disabled={!resultEmailAllowed}
          onCheckedChange={(on) => form.setValue("email_result", on, { shouldDirty: true })}
        />
      </div>
      {errors.root && <InlineError>{errors.root.message}</InlineError>}
      <Button type="submit" disabled={saving || !taskSchema.safeParse(values).success}>
        {saving ? t("Kaydediliyor…") : task ? t("Kaydet") : t("Görevi oluştur")}
      </Button>
    </form>
  )
}
