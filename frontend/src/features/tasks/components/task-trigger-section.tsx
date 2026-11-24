/** Görev olay tetikleyicisi (OT O2): dış sistem görevi imzalı istekle (ya da yöneticinin açtığı gizli adresle)
 * tetikler. Sır ve gizli adres yalnızca oluşturulduğu anda görünür; yenilemek eskisini geçersiz kılar. */
import { useState } from "react"
import { useTranslation } from "react-i18next"
import { CopyButton } from "@/components/shared/copy-button"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import type { Task, TaskTrigger } from "@/features/tasks/api"
import { taskOutTriggerValues } from "@/lib/api-types.gen"
import { enumMap } from "@/lib/enum-map"
import { useConfigureTrigger } from "@/features/tasks/hooks"
import { InlineError } from "@/components/shared/inline-error"

/** Olay tetiğinin JSON gövdesinin üst sınırı (KB; sunucu da uygular). */
const TRIGGER_BODY_MAX_KB = 16

export function TaskTriggerSection({ task, canSecretUrl }: { task: Task; canSecretUrl: boolean }) {
  const { t } = useTranslation()
  const configure = useConfigureTrigger()
  const [shown, setShown] = useState<TaskTrigger | null>(null)
  const set = (mode: TaskTrigger["mode"]) =>
    configure.mutate({ id: task.id, mode }, { onSuccess: (r) => setShown(r.mode === "none" ? null : r) })
  const labels = enumMap(taskOutTriggerValues)<string>({
    none: t("Kapalı"),
    signed: t("İmzalı istek"),
    secret_url: t("Gizli adres"),
  })
  const label = labels[task.trigger]
  return (
    <section aria-labelledby="task-trigger" className="flex flex-col gap-3 rounded-xl border bg-card p-5 shadow-xs">
      <h2 id="task-trigger" className="flex flex-wrap items-center gap-2 text-base font-semibold">
        {t("Olayla tetikle")}
        <StatusBadge tone={task.trigger === "none" ? "neutral" : "success"}>{label}</StatusBadge>
      </h2>
      <p className="text-sm text-muted-foreground">
        {t(
          "Dış sistem (ör. kart kapandığında) görevi bir istekle hemen çalıştırır; isteğin gövdesi görevin talimatına veri olarak eklenir. Zamanlama da çalışmaya devam eder."
        )}
      </p>
      {shown && (
        <div role="status" className="flex flex-col gap-2 rounded-lg border border-warning/40 bg-warning/5 p-3 text-sm">
          <span className="font-medium">{t("Yalnızca şimdi görünür, sakla:")}</span>
          <Secret label={t("Adres")} value={shown.url ?? ""} />
          {shown.secret && <Secret label={t("İmza sırrı")} value={shown.secret} />}
          {shown.mode === "signed" && (
            <p className="text-xs text-muted-foreground">
              {t(
                'POST, JSON gövde (en çok {{max}} KB). X-Hisar-Signature başlığı: t=<zaman>,v1=<HMAC-SHA256(t + "." + gövde)>, 5 dakika geçerli. Aynı Idempotency-Key ikinci kez çalıştırmaz.',
                { max: TRIGGER_BODY_MAX_KB }
              )}
            </p>
          )}
          <Button type="button" variant="ghost" size="sm" className="self-start" onClick={() => setShown(null)}>
            {t("Kaydettim")}
          </Button>
        </div>
      )}
      {configure.isError && <InlineError error={configure.error} />}
      <div className="flex flex-wrap items-center gap-2">
        <Button size="sm" variant="outline" disabled={configure.isPending} onClick={() => set("signed")}>
          {task.trigger === "signed" ? t("İmza sırrını yenile") : t("İmzalı tetiği aç")}
        </Button>
        {canSecretUrl && (
          <Button size="sm" variant="ghost" disabled={configure.isPending} onClick={() => set("secret_url")}>
            {task.trigger === "secret_url" ? t("Gizli adresi yenile") : t("Gizli adres oluştur")}
          </Button>
        )}
        {task.trigger !== "none" && (
          <Button
            size="sm"
            variant="ghost"
            className="text-destructive hover:text-destructive"
            disabled={configure.isPending}
            onClick={() => set("none")}
          >
            {t("Tetiği kapat")}
          </Button>
        )}
      </div>
    </section>
  )
}

function Secret({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex flex-wrap items-center gap-2">
      <span className="w-20 shrink-0 text-xs text-muted-foreground">{label}</span>
      <code className="min-w-0 flex-1 rounded bg-muted px-2 py-1 font-mono text-xs break-all" translate="no">
        {value}
      </code>
      <CopyButton value={value} />
    </div>
  )
}
