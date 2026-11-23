import type { ReactNode } from "react"
import { ThumbsDownIcon, ThumbsUpIcon } from "lucide-react"
import { Trans, useTranslation } from "react-i18next"

import { formatPercent } from "@/lib/format"
import { k } from "@/lib/i18n"
import type { AssistantInsights } from "../api"
import { lookup } from "@/lib/lookup"

const REASON_LABELS = {
  wrong: k("Yanlış bilgi"),
  incomplete: k("Eksik; dokümanlarda olmalıydı"),
  bad_source: k("Kaynak yanlış ya da ilgisiz"),
  irrelevant: k("Soruma cevap değil"),
  other: k("Diğer"),
} as const

const pct = (part: number, whole: number) => formatPercent(part, whole)

/**
 * Memnuniyet (ADR-036): kullanıcıların 👍/👎 sayıları ve 👎 nedenleri — yalnızca sayı; kimin, neyi sorduğu yok.
 * Paylaşılmış geri bildirimler değerlendirme adayıdır (`candidates` eylemi).
 */
export function Satisfaction({ insights, candidates }: { insights: AssistantInsights; candidates?: ReactNode }) {
  const { t } = useTranslation()
  const s = insights.satisfaction
  const total = s.up + s.down
  const reasons = Object.entries(s.reasons).sort((a, b) => b[1] - a[1])
  return (
    <section className="flex flex-col gap-3 rounded-xl border bg-card p-5 shadow-xs">
      <div className="flex flex-col gap-1">
        <h3 className="text-base font-semibold">{t("Memnuniyet")}</h3>
        <p className="text-label text-muted-foreground">
          {t("Kullanıcıların cevaplara verdiği geri bildirim. Yalnızca sayılar; kimin ne sorduğu görünmez.")}
        </p>
      </div>
      {total === 0 ? (
        <p className="text-sm text-muted-foreground">
          <Trans
            i18nKey="Bu dönemde geri bildirim yok. Kullanıcılar sohbette cevabın altındaki <up/> / <down/> ile verir."
            components={{
              up: <ThumbsUpIcon aria-label={t("Beğendim")} className="inline size-3.5 align-[-2px]" />,
              down: <ThumbsDownIcon aria-label={t("Beğenmedim")} className="inline size-3.5 align-[-2px]" />,
            }}
          />
        </p>
      ) : (
        <div className="flex flex-col gap-3">
          <div className="flex flex-wrap items-center gap-4 text-sm tabular-nums">
            <span className="flex items-center gap-1.5">
              <ThumbsUpIcon aria-hidden className="size-4 text-success" />
              {t("{{count}} beğeni", { count: s.up })}
            </span>
            <span className="flex items-center gap-1.5">
              <ThumbsDownIcon aria-hidden className="size-4 text-destructive" />
              {t("{{count}} beğenmeme", { count: s.down })}
            </span>
            <span className="text-muted-foreground">{t("Memnuniyet {{rate}}", { rate: pct(s.up, total) })}</span>
          </div>
          {reasons.length > 0 && (
            <ul className="flex flex-col gap-1.5" aria-label={t("Beğenmeme nedenleri")}>
              {reasons.map(([reason, n]) => (
                <li key={reason} className="flex items-center gap-3 text-label">
                  <span className="w-56 shrink-0 truncate">{t(lookup(REASON_LABELS, reason) ?? reason)}</span>
                  <span className="h-2 flex-1 overflow-hidden rounded-full bg-muted" aria-hidden>
                    <span className="block h-full bg-destructive/60" style={{ width: pct(n, s.down) }} />
                  </span>
                  <span className="w-8 text-right text-muted-foreground tabular-nums">{n}</span>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
      {s.pending_candidates > 0 && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-md bg-muted/50 p-3 text-label">
          <span>
            {t("{{count}} paylaşılmış geri bildirim değerlendirme setine eklenmeyi bekliyor.", {
              count: s.pending_candidates,
            })}
          </span>
          {candidates}
        </div>
      )}
    </section>
  )
}

/**
 * Eksik bilgi (ADR-036): asistanın bulamadığı konular kurumun doküman eksiğini gösterir. Kaynaklar: koşu özetindeki
 * "bulamadım" oranı (ADR-031), "eksik" nedenli 👎, açıksa soru konularındaki bulunamayanlar (ADR-033).
 */
export function MissingKnowledge({ insights, upload }: { insights: AssistantInsights; upload?: ReactNode }) {
  const { t } = useTranslation()
  const h = insights.health
  const incomplete = insights.satisfaction.reasons.incomplete ?? 0
  const topics = insights.topics
    .filter((x) => x.not_found > 0)
    .sort((a, b) => b.not_found - a.not_found)
    .slice(0, 5)
  const nothing = !h?.not_found && !incomplete && topics.length === 0
  return (
    <section className="flex flex-col gap-3 rounded-xl border bg-card p-5 shadow-xs">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="flex flex-col gap-1">
          <h3 className="text-base font-semibold">{t("Eksik bilgi")}</h3>
          <p className="text-label text-muted-foreground">
            {t(
              "Asistanın dokümanlarda bulamadığı konular. Bu konularda doküman yüklemek cevapları doğrudan iyileştirir."
            )}
          </p>
        </div>
        {!nothing && upload}
      </div>
      {nothing ? (
        <p className="text-sm text-muted-foreground">{t("Bu dönemde bulunamayan bir konu görünmüyor.")}</p>
      ) : (
        <div className="flex flex-col gap-3">
          <dl className="grid grid-cols-2 gap-3 text-sm sm:max-w-md">
            <div className="flex flex-col">
              <dt className="text-label text-muted-foreground">{t("Bulamadım oranı")}</dt>
              <dd className="tabular-nums">{h ? pct(h.not_found, h.runs) : "—"}</dd>
            </div>
            <div className="flex flex-col">
              <dt className="text-label text-muted-foreground">{t("Eksik diye işaretlenen")}</dt>
              <dd className="tabular-nums">{incomplete}</dd>
            </div>
          </dl>
          {topics.length > 0 ? (
            <ol className="flex flex-col divide-y" aria-label={t("En çok bulunamayan konular")}>
              {topics.map((topic, i) => (
                <li key={i} className="flex items-center justify-between gap-3 py-2 text-sm">
                  <span className="min-w-0 flex-1">{topic.label}</span>
                  <span className="shrink-0 text-label text-muted-foreground tabular-nums">
                    {t("{{count}} kez bulamadı", { count: topic.not_found })}
                  </span>
                </li>
              ))}
            </ol>
          ) : (
            !insights.topics_enabled && (
              <p className="text-label text-muted-foreground">
                {t("Hangi konularda bulamadığını görmek için soru konularını aç (aşağıda).")}
              </p>
            )
          )}
        </div>
      )}
    </section>
  )
}
