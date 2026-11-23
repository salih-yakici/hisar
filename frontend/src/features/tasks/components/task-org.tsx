/** Görevler sayfasının kurum satırı (OT O4): son 7 günde görevlerin kendisi yaptığı işlemler, kurumun "tam otonomiye
 * izin ver" ayarı (yalnızca kurum sahibi değiştirir; kapatınca kademe 4 görevler 3'e iner) ve "Tam otonomiyi durdur"
 * (yönetici; kademe 4 görev varsa). */
import { useTranslation } from "react-i18next"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import { Switch } from "@/components/ui/switch"
import { errorMessage } from "@/lib/errors"
import { useUpdateTaskSettings, useStopFullAutonomy, useTaskSettings, useTaskWeekly, useTasks } from "../hooks"

export function TaskOrg({ canToggle, canStop }: { canToggle: boolean; canStop: boolean }) {
  const { t } = useTranslation()
  const weekly = useTaskWeekly()
  const settings = useTaskSettings()
  const tasks = useTasks()
  const save = useUpdateTaskSettings()
  const stop = useStopFullAutonomy()
  const full = (tasks.data ?? []).filter((x) => x.level === 4).length
  const toggle = async (on: boolean) => {
    try {
      const out = await save.mutateAsync(on)
      toast.success(
        on
          ? t("Tam otonomiye izin verildi.")
          : t("Tam otonomi kapatıldı; {{count}} görev kurallara uyanları yapan kademeye indi.", { count: out.lowered })
      )
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }
  const stopAll = async () => {
    try {
      const out = await stop.mutateAsync()
      toast.success(t("{{count}} görev kurallara uyanları yapan kademeye indi.", { count: out.count }))
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }
  const w = weekly.data
  return (
    <div className="flex flex-col gap-3 rounded-xl border bg-card p-4 shadow-xs">
      {w && (
        <p className="text-sm" aria-live="polite">
          {t("Son 7 günde görevler {{count}} işlemi kendisi yaptı", { count: w.auto_writes })}
          {w.failed > 0 && ` · ${t("{{count}} başarısız", { count: w.failed })}`}
          {w.lowered > 0 && ` · ${t("{{count}} kademe inişi", { count: w.lowered })}`}
        </p>
      )}
      {settings.data && (
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="flex min-w-0 flex-col gap-0.5">
            <label htmlFor="full-autonomy" className="text-sm font-medium">
              {t("Tam otonomiye izin ver")}
            </label>
            <p id="full-autonomy-description" className="text-label text-muted-foreground">
              {settings.data.platform_allows
                ? t(
                    "Açıkken şartları tutan görevler, başka bir kurum sahibinin onayıyla onaylı yazma listesindeki bütün işlemleri kendisi yapabilir. Yalnızca kurum sahibi değiştirir."
                  )
                : t("Tam otonomi bu kurulumda platformca kapalı.")}
            </p>
          </div>
          <Switch
            id="full-autonomy"
            aria-describedby="full-autonomy-description"
            checked={settings.data.full_autonomy}
            disabled={!canToggle || save.isPending || !settings.data.platform_allows}
            onCheckedChange={(on) => void toggle(on)}
          />
        </div>
      )}
      {canStop && full > 0 && (
        <Button
          size="sm"
          variant="ghost"
          className="self-start text-destructive hover:text-destructive"
          disabled={stop.isPending}
          onClick={() => void stopAll()}
        >
          {t("Tam otonomiyi durdur ({{count}} görev)", { count: full })}
        </Button>
      )}
    </div>
  )
}
