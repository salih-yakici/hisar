import { type ReactNode, useEffect, useRef, useState } from "react"
import { PlayIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { messageForCode } from "@/lib/errors"
import { runStatusValues } from "@/lib/api-types.gen"
import { enumMap } from "@/lib/enum-map"
import { formatDateTime, formatPercent } from "@/lib/format"
import { k } from "@/lib/i18n"
import { oneOf } from "@/lib/lookup"
import { isActive } from "../api"
import { useEvalCandidates, useEvalCases, useEvalRun, useEvalRuns, useStartEvalRun } from "../hooks/use-evaluations"
import { previousDone, score } from "../report"
import { EVAL_TABS, type EvalDraft, type EvalRun, type EvalSearch, type EvalTarget } from "../types"
import { CandidateList } from "./candidate-list"
import { CaseEditor } from "./case-editor"
import { ChecksBadge } from "./checks-badge"
import { ComparePanel } from "./compare-panel"
import { RunBar } from "./run-bar"
import { RunResults } from "./run-results"
import { InlineError } from "@/components/shared/inline-error"
import type { StatusTone } from "@/components/shared/status-badge"

const STATUS = enumMap(runStatusValues)<{ label: string; tone: StatusTone }>({
  queued: { label: k("Sırada"), tone: "neutral" },
  running: { label: k("Sürüyor"), tone: "warning" },
  done: { label: k("Bitti"), tone: "success" },
  failed: { label: k("Hata"), tone: "danger" },
  cancelled: { label: k("İptal edildi"), tone: "neutral" },
})

/**
 * Asistan değerlendirmesi (ADR-024): kurumun kendi soru seti (altın cevaplar), arka planda koşu, rapor ve
 * iki koşunun karşılaştırması (IAK). `draft` verilirse kaydedilmemiş form ayarlarıyla koşar. Sonuç kaydı engellemez.
 */
export function EvalPanel({
  assistantId,
  draft,
  search,
  onSearch,
  environments,
  notes,
  onRunsSettled,
}: {
  assistantId: string
  draft: EvalDraft | null
  /** Sekme ve karşılaştırılan koşular URL'de (rota verir); sekme yoksa sonuçlar ya da soru seti */
  search: EvalSearch
  onSearch: (next: EvalSearch) => void
  /** Ortam sürümleri (ADR-047): varsa test / üretim sürümü de değerlendirilebilir */
  environments?: { test: number | null; production: number | null }
  /** Koşu çubuğundaki uyarılar (DAK): asistanın ayarını bilen adım verir */
  notes?: ReactNode
  /** Etkin koşu (sırada / sürüyor) bitince bir kez çağrılır (ör. yayın kuralları kutusunu tazelemek için) */
  onRunsSettled?: () => void
}) {
  const { t } = useTranslation()
  const cases = useEvalCases(assistantId)
  const runs = useEvalRuns(assistantId)
  const candidates = useEvalCandidates(assistantId)
  const [selected, setSelected] = useState<string | null>(null)
  const setTab = (tab: EvalSearch["tab"]) => onSearch({ tab })
  // Adaylardan sete eklenen soru sayısı (bu oturumda): "Şimdi değerlendir" kısayolu için (ADR-036)
  const [accepted, setAccepted] = useState(0)
  const start = useStartEvalRun(assistantId)
  const [target, setTarget] = useState<EvalTarget>("draft")
  const [repeats, setRepeats] = useState(1)
  const [recordQuestion, setRecordQuestion] = useState<string | undefined>()
  // Önceki çizimde etkin koşu vardı, şimdi yok: koşu bitti (yoklama runsQueryOptions'ta)
  const active = runs.data?.some(isActive) ?? false
  const wasActive = useRef(active)
  useEffect(() => {
    if (wasActive.current && !active) onRunsSettled?.()
    wasActive.current = active
  }, [active, onRunsSettled])

  function startRun() {
    start.mutate(
      { assistantId, draft, target, repeats },
      {
        onSuccess: (run) => {
          setSelected(run.id)
          setTab("results")
          setAccepted(0)
        },
      }
    )
  }

  if (cases.isPending || runs.isPending) return <LoadingSkeleton rows={3} />
  if (cases.isError) return <ErrorState error={cases.error} onRetry={() => cases.refetch()} />
  if (runs.isError) return <ErrorState error={runs.error} onRetry={() => runs.refetch()} />
  const runId = selected ?? runs.data[0]?.id ?? null
  const current = runs.data.find((r) => r.id === runId)
  const hasRuns = runs.data.length > 0
  // Koşu yokken Sonuçlar ve Geçmiş kapalı: URL'den gelse de soru seti açılır
  const activeTab =
    search.tab && (hasRuns || !["results", "history"].includes(search.tab)) ? search.tab : hasRuns ? "results" : "set"
  const cannotStart = start.isPending || (runs.data[0] != null && isActive(runs.data[0]))
  return (
    <section aria-labelledby="evaluation-title" className="flex flex-col gap-4">
      <div className="flex flex-col gap-1">
        <h3 id="evaluation-title" className="text-base font-semibold">
          {t("Değerlendirme")}
        </h3>
        <p className="text-label text-muted-foreground">
          {t(
            "Kendi sorularını ve beklediğin cevapları ekle; asistan her soruyu cevaplar, bir yargıç model beklenen cevapla karşılaştırır. Talimatı değiştirince yeniden koşup önceki sonuçla karşılaştır."
          )}
        </p>
      </div>
      <RunBar
        assistantId={assistantId}
        draft={draft}
        caseCount={cases.data.length}
        latest={runs.data[0]}
        start={start}
        onStart={() => void startRun()}
        target={target}
        onTarget={setTarget}
        repeats={repeats}
        onRepeats={setRepeats}
        environments={environments}
        notes={notes}
      />
      <Tabs
        value={activeTab}
        onValueChange={(next) => oneOf(EVAL_TABS, next) && setTab(next)}
        className="min-w-0 gap-4"
      >
        <TabsList className="max-w-full justify-start overflow-x-auto">
          <TabsTrigger value="results" disabled={!current}>
            {t("Sonuçlar")}
          </TabsTrigger>
          <TabsTrigger value="compare">{t("Karşılaştır")}</TabsTrigger>
          <TabsTrigger value="set">{t("Soru seti ({{count}})", { count: cases.data.length })}</TabsTrigger>
          <TabsTrigger value="history" disabled={!runs.data.length}>
            {t("Geçmiş")}
          </TabsTrigger>
          <TabsTrigger value="candidates">
            {candidates.data?.length ? t("Adaylar ({{count}})", { count: candidates.data.length }) : t("Adaylar")}
          </TabsTrigger>
        </TabsList>
        <TabsContent value="results">
          {current && (
            <RunReport
              assistantId={assistantId}
              run={current}
              runs={runs.data}
              onCompare={(base) => onSearch({ tab: "compare", base, other: current.id })}
            />
          )}
        </TabsContent>
        <TabsContent value="compare">
          <ComparePanel
            assistantId={assistantId}
            runs={runs.data}
            selected={search}
            onSelect={onSearch}
            hasCases={cases.data.length > 0}
            onAddCases={() => setTab("set")}
            onStart={startRun}
            startDisabled={cannotStart}
          />
        </TabsContent>
        <TabsContent value="set">
          <CaseEditor
            key={cases.dataUpdatedAt}
            assistantId={assistantId}
            cases={cases.data}
            recordQuestion={recordQuestion}
          />
        </TabsContent>
        <TabsContent value="candidates" className="flex flex-col gap-3">
          {accepted > 0 && (
            <div
              role="status"
              className="flex flex-wrap items-center justify-between gap-2 rounded-md bg-muted/50 p-3 text-label"
            >
              <span>
                {t("{{count}} soru sete eklendi. Düzelmeyi görmek için değerlendirmeyi yeniden çalıştır.", {
                  count: accepted,
                })}
              </span>
              <Button size="sm" onClick={() => void startRun()} disabled={cannotStart}>
                <PlayIcon aria-hidden /> {start.isPending ? t("Başlatılıyor…") : t("Şimdi değerlendir")}
              </Button>
            </div>
          )}
          <CandidateList
            assistantId={assistantId}
            onAccepted={() => setAccepted((n) => n + 1)}
            onRecord={(question) => {
              setRecordQuestion(question)
              setTab("set")
            }}
          />
        </TabsContent>
        <TabsContent value="history">
          <RunHistory
            runs={runs.data}
            selected={runId}
            onSelect={(id) => {
              setSelected(id)
              setTab("results")
            }}
          />
        </TabsContent>
      </Tabs>
    </section>
  )
}

function RunReport({
  assistantId,
  run,
  runs,
  onCompare,
}: {
  assistantId: string
  run: EvalRun
  runs: EvalRun[]
  onCompare: (base: string) => void
}) {
  const { t } = useTranslation()
  const detail = useEvalRun(assistantId, run.id)
  const previous = run.status === "done" ? previousDone(runs, run) : undefined
  if (detail.isPending) return <LoadingSkeleton rows={3} />
  if (detail.isError) return <ErrorState error={detail.error} onRetry={() => detail.refetch()} />
  const d = detail.data
  const status = STATUS[d.run.status]
  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-end gap-x-6 gap-y-3">
        <div className="flex flex-col">
          <span className="text-xs text-muted-foreground">{t("Başarı")}</span>
          <span className="text-3xl font-semibold tabular-nums">{formatPercent(score(d.run))}</span>
        </div>
        <dl className="flex flex-wrap gap-x-5 gap-y-1 text-sm">
          <Stat label={k("Geçti")} value={d.run.passed} />
          <Stat label={k("Kısmen")} value={d.run.partial} />
          <Stat label={k("Geçmedi")} value={d.run.failed} />
          <Stat label={k("Toplam")} value={d.run.total} />
          {d.run.repeats > 1 && <Stat label={k("Kararsız soru")} value={d.run.unstable} />}
        </dl>
        <div className="flex flex-wrap items-center gap-2">
          <StatusBadge tone={status.tone}>{t(status.label)}</StatusBadge>
          {d.run.draft && <StatusBadge tone="neutral">{t("Kaydedilmemiş ayarlar")}</StatusBadge>}
          {d.run.repeats > 1 && <StatusBadge tone="neutral">{t("{{n}} tekrar", { n: d.run.repeats })}</StatusBadge>}
          {d.run.target !== "draft" && d.run.version != null && (
            <StatusBadge tone="neutral">
              {d.run.target === "test"
                ? t("Test v{{v}}", { v: d.run.version })
                : t("Üretim v{{v}}", { v: d.run.version })}
            </StatusBadge>
          )}
          {previous && (
            <>
              <ChecksBadge assistantId={assistantId} base={previous.id} other={run.id} />
              <Button type="button" variant="outline" size="sm" onClick={() => onCompare(previous.id)}>
                {t("Karşılaştır")}
              </Button>
            </>
          )}
        </div>
      </div>
      {d.run.error && (
        <InlineError>
          {t("Koşu tamamlanamadı:")} {messageForCode(d.run.error)}
        </InlineError>
      )}
      <p className="text-xs text-muted-foreground">
        {t(
          "Yerel geliştirmede aynı model hem cevaplar hem yargılar; sonuçları önizleme say. Sunucuda yargıç ayrı yapılandırılır."
        )}
      </p>
      <RunResults results={d.results} />
    </div>
  )
}

function Stat({ label, value }: { label: string; value: number }) {
  const { t } = useTranslation()
  return (
    <div className="flex items-baseline gap-1.5">
      <dt className="text-muted-foreground">{t(label)}</dt>
      <dd className="font-semibold tabular-nums">{value}</dd>
    </div>
  )
}

function RunHistory({
  runs,
  selected,
  onSelect,
}: {
  runs: EvalRun[]
  selected: string | null
  onSelect: (id: string) => void
}) {
  const { t } = useTranslation()
  return (
    <ul className="flex flex-col divide-y rounded-lg border bg-card" aria-label={t("Geçmiş")}>
      {runs.map((r) => {
        const status = STATUS[r.status]
        return (
          <li key={r.id}>
            <button
              type="button"
              onClick={() => onSelect(r.id)}
              aria-current={r.id === selected ? "true" : undefined}
              className="flex w-full flex-wrap items-center gap-3 px-4 py-3 text-left text-sm outline-none hover:bg-secondary/50 focus-visible:ring-3 focus-visible:ring-ring/50 aria-[current]:bg-primary/5"
            >
              <span className="w-28 font-semibold tabular-nums">
                {r.status === "done" ? formatPercent(score(r)) : `${r.done}/${r.total}`}
              </span>
              <StatusBadge tone={status.tone}>{t(status.label)}</StatusBadge>
              {r.draft && <StatusBadge tone="neutral">{t("Kaydedilmemiş ayarlar")}</StatusBadge>}
              <span className="ml-auto text-xs text-muted-foreground tabular-nums">{formatDateTime(r.created_at)}</span>
            </button>
          </li>
        )
      })}
    </ul>
  )
}
