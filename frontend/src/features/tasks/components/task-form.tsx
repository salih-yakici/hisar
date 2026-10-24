/** Görev formu (OT O1–O2): ad, yayındaki asistan, talimat, zamanlama kalıbı, kademe (yazma), bildirim, sonuç
 * e-postası (TB3: kurum açtıysa). */
import { useState } from "react"
import type { FormEvent } from "react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"
import { FormField } from "@/components/shared/form-field"
import { Button } from "@/components/ui/button"
import { DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { Switch } from "@/components/ui/switch"
import { Textarea } from "@/components/ui/textarea"
import { errorMessage } from "@/lib/errors"
import { k } from "@/lib/i18n"
import type { Task, TaskInput } from "../api"
import { useCreateTask, useTaskAssistants, useTaskLimits, useUpdateTask } from "../hooks"
import { DEFAULT_SCHEDULE, fromCron, toCron } from "../schedule"
import type { Preset, Schedule } from "../schedule"

const WEEKDAYS = ["1", "2", "3", "4", "5", "6", "7"] as const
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
  const [name, setName] = useState(task?.name ?? "")
  const [assistantId, setAssistantId] = useState(task?.assistant_id ?? "")
  const [instructions, setInstructions] = useState(task?.instructions ?? "")
  const [schedule, setSchedule] = useState<Schedule>(task ? fromCron(task.cron) : DEFAULT_SCHEDULE)
  const [notify, setNotify] = useState<TaskInput["notify"]>(task?.notify ?? "failure")
  const [level, setLevel] = useState<NonNullable<TaskInput["level"]>>(task?.level ?? 0)
  const [emailResult, setEmailResult] = useState(task?.email_result ?? false)
  const limits = useTaskLimits()
  const resultEmailAllowed = limits.data?.limits.find((r) => r.key === "task_result_email")?.value === 1
  const saving = create.isPending || update.isPending
  const error = create.error ?? update.error
  const set = (patch: Partial<Schedule>) => setSchedule((s) => ({ ...s, ...patch }))
  const dayLabel: Record<(typeof WEEKDAYS)[number], string> = {
    "1": t("Pazartesi"),
    "2": t("Salı"),
    "3": t("Çarşamba"),
    "4": t("Perşembe"),
    "5": t("Cuma"),
    "6": t("Cumartesi"),
    "7": t("Pazar"),
  }

  async function submit(e: FormEvent) {
    e.preventDefault()
    const body: TaskInput = {
      name,
      assistant_id: assistantId,
      instructions,
      cron: toCron(schedule),
      notify,
      level,
      email_result: emailResult && resultEmailAllowed,
    }
    try {
      if (task) await update.mutateAsync({ id: task.id, ...body })
      else await create.mutateAsync(body)
    } catch {
      return
    }
    toast.success(
      task
        ? t("Görev güncellendi.")
        : t("Görev oluşturuldu. İlk çalışmasını beklemeden “Şimdi çalıştır” ile deneyebilirsin.")
    )
    onDone()
  }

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
      <FormField id="gorev-ad" label={t("Görev adı")}>
        {(aria) => (
          <Input id="gorev-ad" {...aria} value={name} maxLength={80} onChange={(e) => setName(e.target.value)} />
        )}
      </FormField>
      <FormField
        id="gorev-asistan"
        label={t("Asistan")}
        help={assistants.data?.length === 0 ? t("Yayında asistan yok; önce bir asistanı yayınla.") : undefined}
      >
        {(aria) => (
          <NativeSelect
            id="gorev-asistan"
            {...aria}
            value={assistantId}
            onChange={(e) => setAssistantId(e.target.value)}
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
        id="gorev-talimat"
        label={t("Talimat")}
        help={t(
          "Asistana her çalışmada sorulacak istek (ör. “SCRUM projesindeki açık kartları önceliğe göre özetle”)."
        )}
      >
        {(aria) => (
          <Textarea
            id="gorev-talimat"
            {...aria}
            rows={4}
            maxLength={4000}
            value={instructions}
            onChange={(e) => setInstructions(e.target.value)}
          />
        )}
      </FormField>
      <FormField id="gorev-zaman" label={t("Ne zaman çalışsın")} help={t("Saatler Türkiye saatiyle.")}>
        {(aria) => (
          <NativeSelect
            id="gorev-zaman"
            {...aria}
            value={schedule.preset}
            onChange={(e) => set({ preset: e.target.value as Preset, cron: schedule.cron || toCron(schedule) })}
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
          <FormField id="gorev-gun" label={t("Gün")}>
            {(aria) => (
              <NativeSelect
                id="gorev-gun"
                {...aria}
                value={schedule.weekday}
                onChange={(e) => set({ weekday: e.target.value })}
              >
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
          <FormField id="gorev-saat" label={t("Saat")}>
            {(aria) => (
              <Input
                id="gorev-saat"
                {...aria}
                type="time"
                value={schedule.time}
                onChange={(e) => set({ time: e.target.value })}
              />
            )}
          </FormField>
        )}
        {schedule.preset === "hourly" && (
          <FormField id="gorev-aralik" label={t("Kaç saatte bir")}>
            {(aria) => (
              <Input
                id="gorev-aralik"
                {...aria}
                type="number"
                min={1}
                max={24}
                value={schedule.everyHours}
                onChange={(e) => set({ everyHours: Math.min(24, Math.max(1, Number(e.target.value) || 1)) })}
              />
            )}
          </FormField>
        )}
      </div>
      {schedule.preset === "custom" && (
        <FormField
          id="gorev-cron"
          label={t("Cron ifadesi")}
          help={t("5 alan: dakika saat gün ay haftanın-günü (ör. “30 8 * * 1-5”). En sık saatte bir.")}
        >
          {(aria) => (
            <Input
              id="gorev-cron"
              {...aria}
              className="font-mono text-[13px]"
              spellCheck={false}
              translate="no"
              value={schedule.cron}
              maxLength={100}
              onChange={(e) => set({ cron: e.target.value })}
            />
          )}
        </FormField>
      )}
      <FormField id="gorev-kademe" label={t("Yazma")} help={t(LEVEL_HELP[level])}>
        {(aria) => (
          <NativeSelect
            id="gorev-kademe"
            {...aria}
            value={String(level)}
            onChange={(e) => setLevel(Number(e.target.value) as 0 | 1 | 2 | 3 | 4)}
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
      <FormField id="gorev-bildirim" label={t("E-posta bildirimi")}>
        {(aria) => (
          <NativeSelect
            id="gorev-bildirim"
            {...aria}
            value={notify}
            onChange={(e) => setNotify(e.target.value as TaskInput["notify"])}
          >
            <NativeSelectOption value="failure">{t("Yalnızca başarısız olursa")}</NativeSelectOption>
            <NativeSelectOption value="always">{t("Her çalışmada")}</NativeSelectOption>
            <NativeSelectOption value="none">{t("Gönderme")}</NativeSelectOption>
          </NativeSelect>
        )}
      </FormField>
      <div className="flex items-start justify-between gap-3">
        <div className="flex min-w-0 flex-col gap-0.5">
          <label htmlFor="gorev-sonuc-eposta" className="text-sm font-medium">
            {t("Sonucu e-postayla gönder")}
          </label>
          <p id="gorev-sonuc-eposta-aciklama" className="text-[13px] text-muted-foreground">
            {resultEmailAllowed
              ? t(
                  "Tamamlanan çalışmanın cevabı sana e-postayla gelir; kişisel veriler kurumun koruma kurallarıyla maskelenir. Dosyalar portalda kalır."
                )
              : t("Kurumunda kapalı. Kurum sahibi Görev ayarları › E-posta'dan açabilir.")}
          </p>
        </div>
        <Switch
          id="gorev-sonuc-eposta"
          aria-describedby="gorev-sonuc-eposta-aciklama"
          checked={emailResult && resultEmailAllowed}
          disabled={!resultEmailAllowed}
          onCheckedChange={setEmailResult}
        />
      </div>
      {error && (
        <p role="alert" className="text-sm text-destructive">
          {errorMessage(error)}
        </p>
      )}
      <Button
        type="submit"
        disabled={saving || name.trim().length < 2 || !assistantId || !instructions.trim() || !toCron(schedule)}
      >
        {saving ? t("Kaydediliyor…") : task ? t("Kaydet") : t("Görevi oluştur")}
      </Button>
    </form>
  )
}
