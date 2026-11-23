/** Sesli görüşmenin gövdesi: hata, durum satırı, araya girme, (isteğe bağlı) tur süreleri ve canlı yazı. */
import type { ReactNode } from "react"
import { useTranslation } from "react-i18next"
import type { VoiceCall } from "./use-voice-call"
import { VoiceOrb } from "./voice-orb"
import { formatNumber } from "@/lib/format"

export function VoiceCallStatus({ call }: { call: VoiceCall }) {
  const { t } = useTranslation()
  const { phase, speaker } = call
  return phase === "connecting"
    ? t("Bağlanıyor…")
    : phase === "live"
      ? speaker === "bot"
        ? t("Asistan konuşuyor")
        : speaker === "user"
          ? t("Seni dinliyor")
          : t("Konuşabilirsin")
      : phase === "ended"
        ? t("Görüşme bitti")
        : null
}

export function VoiceCallView({
  call,
  showMetrics = false,
  orb,
}: {
  call: VoiceCall
  showMetrics?: boolean
  /** Kürenin ortası (ör. asistanın avatarı); görüşme başlayınca küre gösterilir. */
  orb?: ReactNode
}) {
  const { t } = useTranslation()
  const { phase, speaker, error, interruptions, metrics, lines } = call
  return (
    <>
      {phase !== "idle" && (
        <div className="flex justify-center py-2">
          <VoiceOrb call={call}>{orb}</VoiceOrb>
        </div>
      )}

      {error && (
        <p
          role="alert"
          className="rounded-md border border-destructive/30 bg-destructive/5 p-3 text-sm text-destructive"
        >
          {error}
        </p>
      )}

      {phase !== "idle" && (
        <div className="flex flex-wrap items-center justify-center gap-x-4 gap-y-1 text-label text-muted-foreground">
          <span className="flex items-center gap-2" aria-live="polite">
            <span
              aria-hidden
              className={`size-2 rounded-full ${phase !== "live" ? "bg-muted-foreground/40" : speaker === "user" ? "bg-primary" : "bg-voice"}`}
            />
            <VoiceCallStatus call={call} />
          </span>
          {interruptions > 0 && <span>{t("Araya girme: {{count}}", { count: interruptions })}</span>}
        </div>
      )}

      {showMetrics && (metrics.stt !== undefined || metrics.llm !== undefined || metrics.tts !== undefined) && (
        <dl className="grid grid-cols-3 gap-2 text-center" aria-label={t("Son turun süreleri")}>
          {(
            [
              ["stt", t("Yazıya dökme")],
              ["llm", t("Yanıtın ilk parçası")],
              ["tts", t("İlk ses")],
            ] as const
          ).map(([key, label]) => (
            <div key={key} className="rounded-md bg-muted/50 p-2">
              <dt className="text-xs text-muted-foreground">{label}</dt>
              <dd className="font-mono text-sm tabular-nums">
                {metrics[key] !== undefined ? t("{{ms}} ms", { ms: formatNumber(metrics[key]) }) : "—"}
              </dd>
            </div>
          ))}
        </dl>
      )}

      {lines.length > 0 && (
        <ol className="flex max-h-80 flex-col gap-2 overflow-y-auto" aria-label={t("Görüşmenin yazısı")}>
          {lines.map((l, i) => (
            <li
              key={i}
              className={`max-w-[85%] rounded-lg px-3 py-2 text-sm break-words ${l.who === "user" ? "self-end bg-primary text-primary-foreground" : "self-start bg-muted"}`}
            >
              <span className="sr-only">{l.who === "user" ? t("Sen: ") : t("Asistan: ")}</span>
              {l.text}
            </li>
          ))}
        </ol>
      )}
    </>
  )
}
