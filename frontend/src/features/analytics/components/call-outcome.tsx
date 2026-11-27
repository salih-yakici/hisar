/** Görüşme sonucu bölümü (GS, ADR-100): şemanın alanları, değer, durum rozeti; geçersizde neden (reddedilen değeri
 * taşımaz), dayanak tur transkriptte gösterilir (saklama süresi dolmuşsa döküm yok, bağlantı gizlenir). Sonuç yoksa
 * bölüm çizilmez. Veri çekmez. */
import { useTranslation } from "react-i18next"

import { StatusBadge, type StatusTone } from "@/components/shared/status-badge"
import { outcomeStatusValues } from "@/lib/api-types.gen"
import { enumMap } from "@/lib/enum-map"
import { formatDateTime, numberFormat } from "@/lib/format"
import { k } from "@/lib/i18n"
import type { VoiceCallDetail } from "../types"

type Outcome = NonNullable<VoiceCallDetail["outcome"]>

const STATUS_TONE = enumMap(outcomeStatusValues)<StatusTone>({
  ok: "success",
  unanswered: "neutral",
  invalid: "danger",
})
const STATUS_LABEL = enumMap(outcomeStatusValues)<string>({
  ok: k("Kaydedildi"),
  unanswered: k("Görüşmede geçmedi"),
  invalid: k("Kural dışı"),
})

const ISO_DATETIME = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d+)?)?(Z|[+-]\d{2}:\d{2})$/ // tam ISO, dilimli

function display(value: unknown, yes: string, no: string): string {
  if (value === null || value === undefined) return "—"
  if (typeof value === "boolean") return value ? yes : no
  if (typeof value === "number") return numberFormat({ maximumFractionDigits: 2 }).format(value) // tutar, tam sayı
  if (typeof value === "string" && ISO_DATETIME.test(value)) return formatDateTime(value) // tarih-saat (tarih ham)
  return String(value)
}

export function CallOutcome({
  outcome,
  purged,
  onTurn,
}: {
  outcome: Outcome
  purged: boolean
  onTurn: (turn: number) => void
}) {
  const { t } = useTranslation()
  return (
    <section
      aria-labelledby="call-outcome"
      className="flex min-w-0 flex-col gap-3 rounded-xl border bg-card p-5 shadow-xs"
    >
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="call-outcome" className="text-base font-semibold">
          {t("Görüşme sonucu")}
        </h2>
        <span className="text-label text-muted-foreground">
          {outcome.schema_name}
          {outcome.assistant_version != null && ` · ${t("sürüm {{n}}", { n: outcome.assistant_version })}`}
          {` · ${formatDateTime(outcome.created_at)}`}
        </span>
      </div>
      <dl className="flex flex-col gap-3">
        {Object.entries(outcome.fields).map(([key, f]) => (
          <div key={key} className="flex flex-col gap-1">
            <div className="flex items-start justify-between gap-3">
              <dt className="min-w-0 font-mono text-label break-words text-muted-foreground">{key}</dt>
              <StatusBadge tone={STATUS_TONE[f.status]}>{t(STATUS_LABEL[f.status])}</StatusBadge>
            </div>
            <dd className="min-w-0 text-sm break-words">
              {display(f.value, t("Evet"), t("Hayır"))}
              {f.turn != null && !purged && (
                <button
                  type="button"
                  className="ml-2 text-label text-primary underline-offset-2 hover:underline focus-visible:underline"
                  aria-label={t("{{key}}: transkriptte gör", { key })}
                  onClick={() => f.turn != null && onTurn(f.turn)}
                >
                  {t("transkriptte gör")}
                </button>
              )}
              {f.reason && <span className="block text-label text-muted-foreground">{f.reason}</span>}
            </dd>
          </div>
        ))}
      </dl>
    </section>
  )
}
