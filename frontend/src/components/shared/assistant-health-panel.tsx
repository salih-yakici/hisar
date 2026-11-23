import { type ReactNode } from "react"
import { Link } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"
import { problemLabel } from "@/lib/problems"

import { guardRuleLabel } from "@/lib/errors"
import { formatDateTime } from "@/lib/format"
import { k, translate } from "@/lib/i18n"
import type { components } from "@/lib/api-types.gen"
import { formatCompact } from "@/lib/format"
import { AssistantHealthTable } from "@/components/shared/assistant-health-table"
import {
  type AssistantHealth,
  Categories,
  ContextCell,
  SatisfactionCell,
  categoryLabel,
  percent,
  seconds,
} from "@/components/shared/assistant-health-parts"

/** Asistan sağlık raporu (kurum analitiği ve operatör konsolu aynı şema). */
export type AssistantHealthReport = components["schemas"]["AssistantHealthReportOut"]
type RecentError = components["schemas"]["RecentErrorOut"]

const REASONS: Record<string, string> = {
  unreachable: k("ulaşılamadı"),
  tool_error: k("hata döndü"),
  timeout: k("zaman aşımı"),
}

/**
 * Asistan sağlığı: gecikme, "bulamadım" oranı, hata oranı (kategoriye göre), koruma engelleri, bağlı sistemler
 * ve son hatalar. Soru/cevap içeriği ve kullanıcı yok — yalnızca sayılar ve destek referansı. Veri çekmez.
 */
export function AssistantHealthPanel({ report, overview }: { report: AssistantHealthReport; overview?: ReactNode }) {
  const { t } = useTranslation()
  return (
    <section aria-labelledby="health-title" className="flex flex-col gap-4">
      <div className="flex flex-col gap-1">
        <h2 id="health-title" className="text-lg font-semibold">
          {t("Asistan sağlığı")}
        </h2>
        <p className="text-sm text-muted-foreground">
          {t(
            "Yalnızca asistan çağrıları (sohbet, API'den asistan, gömülü pencere); doğrudan model çağrıları sayılmaz. Son {{days}} gün tutulur; soru ve cevaplar saklanmaz, değerlendirme koşuları sayılmaz.",
            { days: report.retention_days }
          )}
        </p>
      </div>
      {overview}
      {report.assistants.length === 0 ? (
        <p className="rounded-xl border bg-card p-5 text-sm text-muted-foreground shadow-xs">
          {t("Bu dönemde asistan çağrısı yok.")}
        </p>
      ) : (
        <>
          <AssistantCards rows={report.assistants} />
          <AssistantHealthTable rows={report.assistants} />
        </>
      )}
      <div className="grid gap-4 lg:grid-cols-2">
        <section className="flex flex-col gap-3 rounded-xl border bg-card p-5 shadow-xs">
          <h3 className="text-base font-semibold">{t("Koruma engelleri")}</h3>
          {report.guard_blocks.length === 0 ? (
            <p className="text-sm text-muted-foreground">{t("Bu dönemde koruma kuralına takılan istek yok.")}</p>
          ) : (
            <ul className="flex flex-col gap-2 text-sm">
              {report.guard_blocks.map((g) => (
                <li key={g.rule} className="flex items-baseline justify-between gap-3">
                  <span className="truncate">{guardRuleLabel(g.rule)}</span>
                  <span className="shrink-0 text-muted-foreground tabular-nums">
                    {t("{{count}} kez", { count: g.count })}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </section>
        <section className="flex flex-col gap-3 rounded-xl border bg-card p-5 shadow-xs">
          <div className="flex flex-col gap-0.5">
            <h3 className="text-base font-semibold">{t("Güvenilirlik")}</h3>
            <p className="text-label text-muted-foreground">
              {t("Ajan katmanının yakalayıp yeniden denediği model hataları; çoğu kullanıcıya yansımadan düzeldi.")}
            </p>
          </div>
          {(report.reliability ?? []).length === 0 ? (
            <p className="text-sm text-muted-foreground">{t("Bu dönemde yeniden denenen model hatası yok.")}</p>
          ) : (
            <ul className="flex flex-col gap-2 text-sm">
              {(report.reliability ?? []).map((r) => (
                <li key={r.reason} className="flex items-baseline justify-between gap-3">
                  <span className="truncate">{problemLabel(r.reason)}</span>
                  <span className="shrink-0 text-muted-foreground tabular-nums">
                    {t("{{count}} kez", { count: r.count })}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </section>
        <section className="flex flex-col gap-3 rounded-xl border bg-card p-5 shadow-xs">
          <h3 className="text-base font-semibold">{t("Bağlı sistemler (MCP)")}</h3>
          {report.connections.length === 0 ? (
            <p className="text-sm text-muted-foreground">{t("Bu dönemde bağlı sistem çağrısı yok.")}</p>
          ) : (
            <ul className="flex flex-col gap-2 text-sm">
              {report.connections.map((c) => (
                <li key={c.connection} className="flex flex-col gap-0.5">
                  <div className="flex items-baseline justify-between gap-3">
                    <span className="truncate font-medium">{c.connection}</span>
                    <span className="shrink-0 text-muted-foreground tabular-nums">
                      {t("{{calls}} çağrı · {{rate}} başarısız", {
                        calls: formatCompact(c.calls),
                        rate: percent(c.failed, c.calls),
                      })}
                    </span>
                  </div>
                  {c.failed > 0 && (
                    <span className="text-label text-muted-foreground">
                      {Object.entries(c.failures_by_reason)
                        .map(([r, n]) => `${translate(REASONS[r] ?? r)}: ${n}`)
                        .join(" · ")}
                    </span>
                  )}
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
      <RecentErrors rows={report.recent_errors} />
    </section>
  )
}

function AssistantCards({ rows }: { rows: AssistantHealth[] }) {
  const { t } = useTranslation()
  return (
    <ul className="flex flex-col gap-3 md:hidden">
      {rows.map((r) => (
        <li key={r.slug} className="flex flex-col gap-2 rounded-xl border bg-card p-4 shadow-xs">
          <span className="truncate font-medium">{r.name}</span>
          <dl className="grid grid-cols-2 gap-2 text-sm">
            <div>
              <dt className="text-xs text-muted-foreground">{t("Çağrı")}</dt>
              <dd className="tabular-nums">{formatCompact(r.runs)}</dd>
            </div>
            <div>
              <dt className="text-xs text-muted-foreground">{t("Ortalama / en yavaş %5")}</dt>
              <dd className="tabular-nums">
                {seconds(r.avg_ms)} / {seconds(r.p95_ms)}
              </dd>
            </div>
            <div>
              <dt className="text-xs text-muted-foreground">{t("Bulamadım")}</dt>
              <dd className="tabular-nums">{percent(r.not_found, r.runs)}</dd>
            </div>
            <div>
              <dt className="text-xs text-muted-foreground">{t("Hata")}</dt>
              <dd className="tabular-nums">{percent(r.errors, r.runs)}</dd>
            </div>
            <div>
              <dt className="text-xs text-muted-foreground">{t("Memnuniyet")}</dt>
              <dd className="tabular-nums">
                <SatisfactionCell row={r} />
              </dd>
            </div>
            <div>
              <dt className="text-xs text-muted-foreground">{t("Ort. bağlam")}</dt>
              <dd className="tabular-nums">
                <ContextCell row={r} />
              </dd>
            </div>
          </dl>
          <Categories row={r} />
        </li>
      ))}
    </ul>
  )
}

function RecentErrors({ rows }: { rows: RecentError[] }) {
  const { t } = useTranslation()
  return (
    <section className="flex flex-col gap-3 rounded-xl border bg-card p-5 shadow-xs">
      <div className="flex flex-col gap-1">
        <h3 className="text-base font-semibold">{t("Son hatalar")}</h3>
        <p className="text-label text-muted-foreground">
          {t("Destekle görüşürken referans kodunu ver; ekibimiz aynı isteği bu kodla bulur.")}
        </p>
      </div>
      {rows.length === 0 ? (
        <p className="text-sm text-muted-foreground">{t("Bu dönemde hata yok.")}</p>
      ) : (
        <ol className="flex flex-col divide-y">
          {rows.map((e, i) => (
            <li
              key={`${e.started_at}-${i}`}
              className="flex flex-col gap-1 py-2.5 sm:flex-row sm:items-baseline sm:gap-4"
            >
              <span className="shrink-0 text-label text-muted-foreground tabular-nums sm:w-36">
                {formatDateTime(e.started_at)}
              </span>
              <span className="min-w-0 flex-1 text-sm">
                <span className="font-medium">{e.assistant_name}</span>
                {" · "}
                {categoryLabel(e.error_category)}
                {e.guard_rule && ` (${guardRuleLabel(e.guard_rule)})`}
              </span>
              {e.request_id && (
                <span className="truncate font-mono text-xs text-muted-foreground" translate="no">
                  {t("Referans: {{id}}", { id: e.request_id })}
                </span>
              )}
              {e.run_id && (
                <Link
                  to="/analytics/runs/$runId"
                  params={{ runId: e.run_id }}
                  className="shrink-0 rounded-sm text-xs font-medium text-primary outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
                >
                  {t("Adımları gör")}
                </Link>
              )}
            </li>
          ))}
        </ol>
      )}
    </section>
  )
}
