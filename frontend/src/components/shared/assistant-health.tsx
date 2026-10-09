import type { ReactNode } from "react"
import { useTranslation } from "react-i18next"

import { Badge } from "@/components/ui/badge"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { guardRuleLabel } from "@/lib/errors"
import { formatDateTime, numberFormat } from "@/lib/format"
import { k, translate } from "@/lib/i18n"
import type { components } from "@/lib/api-types.gen"
import { formatCompact } from "@/lib/format"

type AssistantHealthReport = components["schemas"]["AssistantHealthReportOut"]
type AssistantHealth = components["schemas"]["AssistantHealthOut"]
type RecentError = components["schemas"]["RecentErrorOut"]

/** Hata kategorisi (ADR-031): müşterinin ne yapacağını söyleyen ad; "internal" bizim hatamız (referans kodu). */
const CATEGORIES: Record<string, string> = {
  limit: k("Bütçe ya da hız sınırı"),
  guard: k("Koruma kuralı"),
  context: k("Bağlam sınırı"),
  timeout: k("Zaman aşımı"),
  model: k("Model servisi"),
  search: k("Arama servisi"),
  internal: k("Bizim tarafımızda hata"),
}

const REASONS: Record<string, string> = {
  unreachable: k("ulaşılamadı"),
  tool_error: k("hata döndü"),
  timeout: k("zaman aşımı"),
}

const categoryLabel = (c: string) => translate(CATEGORIES[c] ?? CATEGORIES.internal)
const percent = (part: number, whole: number) =>
  whole ? numberFormat({ style: "percent", maximumFractionDigits: 1 }).format(part / whole) : "—"
const seconds = (ms: number) =>
  translate("{{n}} sn", { n: numberFormat({ maximumFractionDigits: 1 }).format(ms / 1000) })

/**
 * Asistan sağlığı: gecikme, "bulamadım" oranı, hata oranı (kategoriye göre), koruma engelleri, bağlı sistemler
 * ve son hatalar. Soru/cevap içeriği ve kullanıcı yok — yalnızca sayılar ve destek referansı. Veri çekmez.
 */
export function AssistantHealthPanel({ report, overview }: { report: AssistantHealthReport; overview?: ReactNode }) {
  const { t } = useTranslation()
  return (
    <section aria-labelledby="saglik-baslik" className="flex flex-col gap-4">
      <div className="flex flex-col gap-1">
        <h2 id="saglik-baslik" className="text-lg font-semibold">
          {t("Asistan sağlığı")}
        </h2>
        <p className="text-sm text-muted-foreground">
          {t("Son {{days}} gün tutulur. Soru ve cevaplar burada saklanmaz; değerlendirme koşuları sayılmaz.", {
            days: report.retention_days,
          })}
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
          <AssistantTable rows={report.assistants} />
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
                    <span className="text-[13px] text-muted-foreground">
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

/** Ortalama bağlam (token): uzun konuşma ve araç çıktıları KV cache'i doldurur (ADR-032); kırpılan geçmiş not. */
function ContextCell({ row }: { row: AssistantHealth }) {
  const { t } = useTranslation()
  if (!row.avg_context_tokens) return <>—</>
  return (
    <span className="flex flex-col items-end">
      <span>{t("{{n}} token", { n: formatCompact(row.avg_context_tokens) })}</span>
      {row.windowed > 0 && (
        <span className="text-xs text-muted-foreground">
          {t("{{count}} konuşmada geçmiş kırpıldı", { count: row.windowed })}
        </span>
      )}
    </span>
  )
}

function Categories({ row }: { row: AssistantHealth }) {
  const entries = Object.entries(row.errors_by_category)
  if (entries.length === 0) return null
  return (
    <span className="flex flex-wrap gap-1">
      {entries.map(([c, n]) => (
        <Badge key={c} variant="secondary" className="font-normal">
          {categoryLabel(c)}: {n}
        </Badge>
      ))}
    </span>
  )
}

/** Memnuniyet (ADR-036/038): 👍 / (👍 + 👎) ve geri bildirim sayısı; geri bildirim yoksa "—". */
function SatisfactionCell({ row }: { row: AssistantHealth }) {
  const total = row.liked + row.disliked
  if (total === 0) return <span className="text-muted-foreground">—</span>
  return (
    <>
      {percent(row.liked, total)} <span className="text-xs text-muted-foreground">({total})</span>
    </>
  )
}

function AssistantTable({ rows }: { rows: AssistantHealth[] }) {
  const { t } = useTranslation()
  return (
    <div className="hidden overflow-x-auto rounded-xl border bg-card shadow-xs md:block">
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>{t("Asistan")}</TableHead>
            <TableHead className="text-right">{t("Çağrı")}</TableHead>
            <TableHead className="text-right">{t("Ortalama süre")}</TableHead>
            <TableHead className="text-right">{t("En yavaş %5")}</TableHead>
            <TableHead className="text-right">{t("Ort. bağlam")}</TableHead>
            <TableHead className="text-right">{t("Bulamadım")}</TableHead>
            <TableHead className="text-right">{t("Hata")}</TableHead>
            <TableHead className="text-right">{t("Memnuniyet")}</TableHead>
            <TableHead>{t("Hata türleri")}</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {rows.map((r) => (
            <TableRow key={r.slug}>
              <TableCell className="max-w-56 truncate font-medium">{r.name}</TableCell>
              <TableCell className="text-right tabular-nums">{formatCompact(r.runs)}</TableCell>
              <TableCell className="text-right tabular-nums">{seconds(r.avg_ms)}</TableCell>
              <TableCell className="text-right tabular-nums">{seconds(r.p95_ms)}</TableCell>
              <TableCell className="text-right tabular-nums">
                <ContextCell row={r} />
              </TableCell>
              <TableCell className="text-right tabular-nums">{percent(r.not_found, r.runs)}</TableCell>
              <TableCell className="text-right tabular-nums">{percent(r.errors, r.runs)}</TableCell>
              <TableCell
                className="text-right tabular-nums"
                title={t("{{up}} beğeni, {{down}} beğenmeme", { up: r.liked, down: r.disliked })}
              >
                <SatisfactionCell row={r} />
              </TableCell>
              <TableCell>
                <Categories row={r} />
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
      <p className="border-t px-4 py-3 text-[13px] text-muted-foreground">
        {t(
          "Bulamadım: asistan dokümanlarda dayanak bulamadı. Oran yüksekse bu konularda doküman eksik olabilir; ilgili dokümanı yükleyip asistana bağla."
        )}
      </p>
    </div>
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
        <p className="text-[13px] text-muted-foreground">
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
              <span className="shrink-0 text-[13px] text-muted-foreground tabular-nums sm:w-36">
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
            </li>
          ))}
        </ol>
      )}
    </section>
  )
}
