import { useTranslation } from "react-i18next"

import { formatDateTime } from "@/lib/format"
import { k } from "@/lib/i18n"
import type { Synthesis } from "../types"

const CHANNEL: Record<string, string> = {
  api: k("API"),
  studio: k("Ses Stüdyosu"),
  preview: k("Onay önizlemesi"),
}

const seconds = (ms: number) => (ms / 1000).toLocaleString("tr-TR", { maximumFractionDigits: 1 })

/** Seslendirme kayıtları (S4b): zaman, ses, kanal, kim, süre, karakter — metin tutulmaz. */
export function SynthesisList({ items, showVoice = true }: { items: Synthesis[]; showVoice?: boolean }) {
  const { t } = useTranslation()
  return (
    <ul className="flex flex-col divide-y rounded-md border">
      {items.map((s) => (
        <li key={s.id} className="flex flex-col gap-0.5 px-4 py-2.5 text-sm sm:flex-row sm:items-baseline sm:gap-3">
          <span className="shrink-0 text-muted-foreground tabular-nums">{formatDateTime(s.created_at)}</span>
          <span className="min-w-0 flex-1 break-words">
            {[showVoice ? s.voice_name : null, t(CHANNEL[s.channel] ?? s.channel), s.actor].filter(Boolean).join(" · ")}
          </span>
          <span className="shrink-0 text-muted-foreground tabular-nums">
            {t("{{seconds}} sn · {{chars}} karakter", { seconds: seconds(s.duration_ms), chars: s.chars })}
          </span>
        </li>
      ))}
    </ul>
  )
}
