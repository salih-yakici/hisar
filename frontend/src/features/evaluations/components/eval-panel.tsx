import { type ReactNode, useEffect, useRef, useState } from "react"
import { PlayIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { messageForCode } from "@/lib/errors"
import { formatPercent } from "@/lib/format"
import { k } from "@/lib/i18n"
import { oneOf } from "@/lib/lookup"
import { isActive } from "../api"
import { useEvalCandidates, useEvalCases, useEvalRun, useEvalRuns, useStartEvalRun } from "../hooks/use-evaluations"
import { baseArm, newestFirst, previousDone, score } from "../report"
import { RUN_STATUS } from "../run-status"
import {
  EVAL_TABS,
  type EvalChanges,
  type EvalDraft,
  type EvalEnvironments,
  type EvalRun,
  type EvalSearch,
  type EvalTarget,
} from "../types"
import { CandidateList } from "./candidate-list"
import { CaseEditor } from "./case-editor"
import { ChecksBadge } from "./checks-badge"
import { ComparePanel } from "./compare-panel"
import { CompareSetup } from "./compare-setup"
import { RunBar } from "./run-bar"
import { RunHistory } from "./run-history"
import { RunResults } from "./run-results"
import { InlineError } from "@/components/shared/inline-error"

/**
 * Asistan değerlendirmesi (ADR-024): kurumun kendi soru seti (altın cevaplar), arka planda koşu, rapor ve
 * iki koşunun karşılaştırması (IAK). `draft` verilirse kaydedilmemiş form ayarlarıyla koşar. Sonuç kaydı engellemez.
 */
export function EvalPanel({
  assistantId,
  draft,
  form,
  changes,
  compareNotes,
  browser,
  search,
  onSearch,
  environments,
  notes,
  onRunsSettled,
}: {
  assistantId: string
  draft: EvalDraft | null
  /** Formun tanımı, değişmemişken de (yan yana koşu hep bununla başlar) */
  form: EvalDraft
  changes: EvalChanges
  /** Yan yana koşunun uyarıları */
  compareNotes?: ReactNode
  /** Asistan tarayıcı kullanıyor */
  browser?: boolean
  /** Sekme ve karşılaştırılan koşular URL'de (rota verir); sekme yoksa sonuçlar ya da soru seti */
  search: EvalSearch
  onSearch: (next: EvalSearch) => void
  /** Ortam sürümleri (ADR-047): varsa test / üretim sürümü de değerlendirilebilir */
  environments?: EvalEnvironments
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
  const list = newestFirst(runs.data)
  const latest = list.at(0)
  const runId = selected ?? latest?.id ?? null
  const current = list.find((r) => r.id === runId)
  const hasRuns = list.length > 0
  // Koşu yokken Sonuçlar ve Geçmiş kapalı: URL'den gelse de soru seti açılır
  const activeTab =
    search.tab && (hasRuns || !["results", "history"].includes(search.tab)) ? search.tab : hasRuns ? "results" : "set"
  const cannotStart = start.isPending || active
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
        latest={latest}
        arm={baseArm(list, latest)}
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
          <TabsTrigger value="history" disabled={!hasRuns}>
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
              runs={list}
              onCompare={(base) => onSearch({ tab: "compare", base, other: current.id })}
            />
          )}
        </TabsContent>
        <TabsContent value="compare" className="flex flex-col gap-4">
          {cases.data.length > 0 && (
            <CompareSetup
              assistantId={assistantId}
              form={form}
              changes={changes}
              environments={environments}
              caseCount={cases.data.length}
              repeats={repeats}
              onRepeats={setRepeats}
              notes={compareNotes}
              disabled={cannotStart}
              onStarted={(run) => {
                setSelected(run.id)
                onSearch({ tab: "compare", base: undefined, other: run.id })
              }}
            />
          )}
          <ComparePanel
            assistantId={assistantId}
            runs={list}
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
            browser={browser}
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
            runs={list}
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
  const status = RUN_STATUS[d.run.status]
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
