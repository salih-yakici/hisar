import { useId } from "react"
import { CheckIcon } from "lucide-react"
import { cn } from "cn"

import { AssistantAvatar, PRESET_AVATARS } from "@/components/shared/assistant-avatar"

/** Hazır avatarların ızgarası (ADR-039): 40 görsel, radyo grubu, ok tuşlarıyla gezilir. */
export function AvatarGrid({
  value,
  name,
  label,
  itemLabel,
  onChange,
}: {
  /** Seçili hazır avatar (`<ikon>-<ton>`) ya da null */
  value: string | null
  /** Avatarların erişilebilir adındaki asistan adı */
  name: string
  label: string
  itemLabel: (n: number) => string
  onChange: (preset: string) => void
}) {
  const groupId = useId()

  function onKey(e: React.KeyboardEvent<HTMLDivElement>, index: number) {
    const cols = 10
    const move = { ArrowRight: 1, ArrowLeft: -1, ArrowDown: cols, ArrowUp: -cols }[e.key]
    if (move === undefined) return
    e.preventDefault()
    const next = (index + move + PRESET_AVATARS.length) % PRESET_AVATARS.length
    onChange(PRESET_AVATARS[next])
    document.getElementById(`${groupId}-${next}`)?.focus()
  }

  return (
    <div role="radiogroup" aria-label={label} className="grid grid-cols-5 gap-2 sm:grid-cols-8 lg:grid-cols-10">
      {PRESET_AVATARS.map((preset, i) => {
        const active = preset === value
        const focusable = active || (!value && i === 0)
        return (
          <div
            key={preset}
            id={`${groupId}-${i}`}
            role="radio"
            aria-checked={active}
            aria-label={itemLabel(i + 1)}
            tabIndex={focusable ? 0 : -1}
            onClick={() => onChange(preset)}
            onKeyDown={(e) => {
              if (e.key === " " || e.key === "Enter") {
                e.preventDefault()
                onChange(preset)
              } else onKey(e, i)
            }}
            className={cn(
              "relative flex aspect-square cursor-pointer items-center justify-center rounded-lg border outline-none hover:border-border-strong focus-visible:ring-3 focus-visible:ring-ring/50",
              active && "border-primary ring-1 ring-primary"
            )}
          >
            <AssistantAvatar avatar={`preset:${preset}`} seed={preset} name={name} size="md" />
            {active && (
              <CheckIcon
                aria-hidden
                className="absolute top-1 right-1 size-3.5 rounded-full bg-primary p-0.5 text-primary-foreground"
              />
            )}
          </div>
        )
      })}
    </div>
  )
}
