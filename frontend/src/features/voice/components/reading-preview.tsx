import { useTranslation } from "react-i18next"

import type { Reading } from "../types"

/** Okunuş önizlemesi: değişen parçalar magenta vurguyla, üzerine gelince özgün yazım. Türkçe metin düzeltme görünür. */
export function ReadingPreview({ text, reading, pending }: { text: string; reading?: Reading; pending: boolean }) {
  const { t } = useTranslation()
  if (!text.trim()) return null
  const parts: { key: string; text: string; original?: string }[] = []
  let cursor = 0
  for (const c of reading?.changes ?? []) {
    if (c.start > cursor) parts.push({ key: `t${cursor}`, text: text.slice(cursor, c.start) })
    parts.push({ key: `c${c.start}`, text: c.spoken, original: c.original })
    cursor = c.end
  }
  if (cursor < text.length) parts.push({ key: `t${cursor}`, text: text.slice(cursor) })
  const changed = reading?.changes.length ?? 0
  return (
    <section
      aria-labelledby="reading-title"
      aria-busy={pending}
      className="flex flex-col gap-2 rounded-md bg-voice-soft/60 p-3"
    >
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h3 id="reading-title" className="text-xs font-medium tracking-widest text-voice uppercase">
          {t("Okunuş")}
        </h3>
        <span className="text-xs text-muted-foreground" aria-live="polite">
          {reading && !reading.changes.length
            ? t("Metin olduğu gibi okunur")
            : changed
              ? t("{{count}} parça okunuşa çevrildi", { count: changed })
              : ""}
        </span>
      </div>
      <p className="leading-relaxed break-words whitespace-pre-wrap">
        {reading
          ? parts.map((p) =>
              p.original ? (
                <mark
                  key={p.key}
                  title={t("Yazılışı: {{original}}", { original: p.original })}
                  className="rounded-sm bg-transparent font-medium text-voice underline decoration-voice/40 underline-offset-4"
                >
                  {p.text}
                </mark>
              ) : (
                <span key={p.key}>{p.text}</span>
              )
            )
          : text}
      </p>
    </section>
  )
}
