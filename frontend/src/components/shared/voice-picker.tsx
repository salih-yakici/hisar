/** Ses seçici (GSS, Y2): tek seçim (radio-group), hazır sesler ve kurum sesleri ayrı grupta; görüşme sesi "Önerilen".
 * Liste çağırandan gelir (`lib/voices/choices` süzer); seçili değer listede olmayabilir, o zaman hiçbiri işaretli
 * değildir (kullanılamayan ses uyarısı çağıranda). "Dinle" (Kabul 5) kartın sağında, seçimi değiştirmez; örneksiz
 * "default" için yok. */

type VoiceListen = { state: VoicePreviewState; toggle: (id: string) => Promise<void> }
import { useId } from "react"
import { Loader2Icon, PlayIcon, SquareIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group"
import { CALL_VOICE, DEFAULT_VOICE } from "@/lib/voice"
import type { Voice } from "@/lib/voices/api"
import type { VoicePreviewState } from "@/lib/voices/use-voice-preview"
import { cn } from "cn"

export function VoicePicker({
  voices,
  value,
  onValueChange,
  disabled,
  invalid,
  labelledBy,
  describedBy,
  listen,
}: {
  voices: readonly Voice[]
  value: string
  onValueChange: (voice: string) => void
  disabled?: boolean
  invalid?: boolean
  labelledBy: string
  describedBy?: string
  /** "Dinle" düğmeleri (`useVoicePreview`); verilmezse düğme yok (ör. `voice.use` izni yok) */
  listen?: VoiceListen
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
                <div
                  key={v.id}
                  className={cn(
                    "flex min-h-11 items-center gap-2 rounded-md border pr-2 transition-[border-color,background-color] duration-150",
                    !disabled && "hover:border-border-strong",
                    checked && "border-voice/60 bg-voice-soft hover:border-voice/60"
                  )}
                >
                  <label
                    htmlFor={itemId}
                    className={cn(
                      "flex min-w-0 flex-1 items-start gap-3 self-stretch py-2.5 pl-3",
                      disabled ? "cursor-not-allowed opacity-70" : "cursor-pointer"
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
                  {listen && v.id !== DEFAULT_VOICE && (
                    <ListenButton
                      name={v.name}
                      phase={listen.state?.id === v.id ? listen.state.phase : null}
                      onToggle={() => void listen.toggle(v.id)}
                    />
                  )}
                </div>
              )
            })}
          </div>
        </div>
      ))}
    </RadioGroup>
  )
}

/** Dinle / Durdur: yüklenirken dönen simge (hareket azaltılmışsa durağan); ikinci basış durdurur. */
function ListenButton({
  name,
  phase,
  onToggle,
}: {
  name: string
  phase: "loading" | "playing" | null
  onToggle: () => void
}) {
  const { t } = useTranslation()
  const Icon = phase === "loading" ? Loader2Icon : phase === "playing" ? SquareIcon : PlayIcon
  return (
    <Button
      type="button"
      variant="outline"
      size="sm"
      className="shrink-0 rounded-full"
      aria-label={phase ? t("{{name}} sesini durdur", { name }) : t("{{name}} sesini dinle", { name })}
      aria-busy={phase === "loading" || undefined}
      onClick={onToggle}
    >
      <Icon aria-hidden className={cn(phase === "loading" && "motion-safe:animate-spin")} />
      {phase ? t("Durdur") : t("Dinle")}
    </Button>
  )
}
