/** Ses seçici (GSS, Y2): tek seçim (radio-group), hazır sesler ve kurum sesleri ayrı grupta; görüşme sesi "Önerilen".
 * Liste çağırandan gelir (`lib/voices/choices` süzer); seçili değer listede olmayabilir, o zaman hiçbiri işaretli
 * değildir (kullanılamayan ses uyarısı çağıranda). */
import { useId } from "react"
import { useTranslation } from "react-i18next"

import { StatusBadge } from "@/components/shared/status-badge"
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group"
import { CALL_VOICE } from "@/lib/voice"
import type { Voice } from "@/lib/voices/api"
import { cn } from "cn"

export function VoicePicker({
  voices,
  value,
  onValueChange,
  disabled,
  invalid,
  labelledBy,
  describedBy,
}: {
  voices: readonly Voice[]
  value: string
  onValueChange: (voice: string) => void
  disabled?: boolean
  invalid?: boolean
  labelledBy: string
  describedBy?: string
}) {
  const { t } = useTranslation()
  const id = useId()
  const presets = voices.filter((v) => v.kind === "preset")
  const clones = voices.filter((v) => v.kind === "clone")
  const groups = [
    { key: "preset", title: t("Hazır sesler"), items: presets },
    { key: "clone", title: t("Kurum sesleri"), items: clones },
  ].filter((g) => g.items.length > 0)
  return (
    <RadioGroup
      aria-labelledby={labelledBy}
      aria-describedby={describedBy}
      aria-invalid={invalid || undefined}
      value={value}
      onValueChange={onValueChange}
      disabled={disabled}
      className="gap-3"
    >
      {groups.map((g) => (
        <div key={g.key} role="group" aria-labelledby={`${id}-${g.key}`} className="flex flex-col gap-1.5">
          <p id={`${id}-${g.key}`} className="text-2xs font-semibold tracking-wide text-muted-foreground uppercase">
            {g.title}
          </p>
          <div className="grid gap-2 sm:grid-cols-2">
            {g.items.map((v) => {
              const itemId = `${id}-${v.id}`
              const checked = v.id === value
              return (
                <label
                  key={v.id}
                  htmlFor={itemId}
                  className={cn(
                    "flex min-h-11 items-start gap-3 rounded-md border px-3 py-2.5 transition-[border-color,background-color] duration-150",
                    disabled ? "cursor-not-allowed opacity-70" : "cursor-pointer hover:border-border-strong",
                    checked && "border-voice/60 bg-voice-soft hover:border-voice/60"
                  )}
                >
                  <RadioGroupItem
                    id={itemId}
                    value={v.id}
                    aria-describedby={v.description ? `${itemId}-help` : undefined}
                    className="mt-0.5"
                  />
                  <span className="flex min-w-0 flex-col gap-0.5">
                    <span className="flex flex-wrap items-center gap-1.5 text-sm font-medium break-words">
                      {v.name}
                      {v.id === CALL_VOICE && <StatusBadge tone="neutral">{t("Önerilen")}</StatusBadge>}
                      {v.kind === "clone" && <StatusBadge tone="neutral">{t("Kurum sesi")}</StatusBadge>}
                    </span>
                    {v.description && (
                      <span id={`${itemId}-help`} className="text-label break-words text-muted-foreground">
                        {v.description}
                      </span>
                    )}
                  </span>
                </label>
              )
            })}
          </div>
        </div>
      ))}
    </RadioGroup>
  )
}
