import { Controller } from "react-hook-form"
import { AlarmClockIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { Switch } from "@/components/ui/switch"
import type { Form } from "./parts"

/** Görevde (AM2): koşular arası görev belleği; her görev koşusu temiz başlar, süreklilik bellekte. Sohbet ve API'de etkisiz. */
export function TaskOptionsCard({ form }: { form: Form }) {
  const { t } = useTranslation()
  const rows = [
    {
      name: "task_memory" as const,
      id: "wz-memory",
      label: t("Görev belleği"),
      help: t(
        "Asistan görevin önceki çalışmalarında yaptıklarını kısa notlarla hatırlar (ör. işlediği kayıtlar); notlar görev ayrıntısında görünür ve silinebilir."
      ),
    },
  ]
  return (
    <div className="flex flex-col gap-3 rounded-lg border p-4">
      <div className="flex items-start gap-3">
        <span className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
          <AlarmClockIcon aria-hidden className="size-4" />
        </span>
        <div className="flex min-w-0 flex-col gap-1">
          <span className="text-sm font-medium">{t("Görevde")}</span>
          <p className="text-[13px] text-muted-foreground">
            {t(
              "Her görev koşusu temiz başlar; önceki koşulardan yalnızca görev belleğindeki notlar gelir. Sohbette ve API'de etkisizdir."
            )}
          </p>
        </div>
      </div>
      {rows.map((r) => (
        <Controller
          key={r.name}
          control={form.control}
          name={r.name}
          render={({ field }) => (
            <div className="flex items-start justify-between gap-4">
              <div className="flex min-w-0 flex-col gap-0.5">
                <label htmlFor={r.id} className="text-sm">
                  {r.label}
                </label>
                <p id={`${r.id}-description`} className="text-[13px] text-muted-foreground">
                  {r.help}
                </p>
              </div>
              <Switch
                id={r.id}
                aria-describedby={`${r.id}-description`}
                checked={field.value}
                onCheckedChange={field.onChange}
              />
            </div>
          )}
        />
      ))}
    </div>
  )
}
