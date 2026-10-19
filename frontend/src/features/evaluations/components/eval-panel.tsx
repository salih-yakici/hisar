import { useState } from "react"
import { PlayIcon, SquareIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { Progress } from "@/components/ui/progress"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { errorMessage, messageForCode } from "@/lib/errors"
import { formatDateTime, numberFormat } from "@/lib/format"
import { k } from "@/lib/i18n"
import { isActive } from "../api"
import {
  useCancelEvalRun,
  useEvalCandidates,
  useEvalCases,
  useEvalRun,
  useEvalRuns,
  useStartEvalRun,
} from "../hooks/use-evaluations"
import { changes, previousDone, score } from "../report"
import type { EvalDraft, EvalRun, EvalTarget } from "../types"
import { CandidateList } from "./candidate-list"
import { CaseEditor } from "./case-editor"
import { RunResults } from "./run-results"

const STATUS: Record<string, { label: string; tone: "success" | "warning" | "danger" | "neutral" }> = {
  queued: { label: k("Sırada"), tone: "neutral" },
  running: { label: k("Sürüyor"), tone: "warning" },
  done: { label: k("Bitti"), tone: "success" },
  failed: { label: k("Hata"), tone: "danger" },
  cancelled: { label: k("İptal edildi"), tone: "neutral" },
}

/**
 * Asistan değerlendirmesi (ADR-024): kurumun kendi soru seti (altın cevaplar), arka planda koşu, rapor ve
 * önceki koşuyla karşılaştırma. `draft` verilirse kaydedilmemiş form ayarlarıyla koşar. Sonuç kaydı engellemez.
 */
export function EvalPanel({
  assistantId,
  draft,
  initialTab,
  environments,
}: {
  assistantId: string
  draft: EvalDraft | null
  /** Açılışta seçili sekme (ör. "adaylar" — istatistikten gelince) */
  initialTab?: string
  /** Ortam sürümleri (ADR-047): varsa test / üretim sürümü de değerlendirilebilir */
  environments?: { test: number | null; production: number | null }
}) {
  const { t } = useTranslation()
  const cases = useEvalCases(assistantId)
  const runs = useEvalRuns(assistantId)
  const candidates = useEvalCandidates(assistantId)
  const [selected, setSelected] = useState<string | null>(null)
  const [tab, setTab] = useState<string | null>(initialTab ?? null)
  // Adaylardan sete eklenen soru sayısı (bu oturumda): "Şimdi değerlendir" kısayolu için (ADR-036)
  const [accepted, setAccepted] = useState(0)
  const start = useStartEvalRun(assistantId)
  const [target, setTarget] = useState<EvalTarget>("draft")
  const [repeats, setRepeats] = useState(1)

  async function startRun() {
    try {
      const run = await start.mutateAsync({ assistantId, draft, target, repeats })
      setSelected(run.id)
      setTab("sonuclar")
      setAccepted(0)
    } catch {
      // hata RunBar'da
    }
  }

  if (cases.isPending || runs.isPending) return <LoadingSkeleton rows={3} />
  if (cases.isError) return <ErrorState error={cases.error} onRetry={() => cases.refetch()} />
  if (runs.isError) return <ErrorState error={runs.error} onRetry={() => runs.refetch()} />
  const runId = selected ?? runs.data[0]?.id ?? null
  const current = runs.data.find((r) => r.id === runId)
  const activeTab = tab ?? (runs.data.length ? "sonuclar" : "set")
  return (
    <section aria-labelledby="degerlendirme-baslik" className="flex flex-col gap-4">
      <div className="flex flex-col gap-1">
        <h3 id="degerlendirme-baslik" className="text-base font-semibold">
          {t("Değerlendirme")}
        </h3>
        <p className="text-[13px] text-muted-foreground">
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
      />
      <Tabs value={activeTab} onValueChange={setTab} className="gap-4">
        <TabsList>
          <TabsTrigger value="sonuclar" disabled={!current}>
            {t("Sonuçlar")}
          </TabsTrigger>
          <TabsTrigger value="set">{t("Soru seti ({{count}})", { count: cases.data.length })}</TabsTrigger>
          <TabsTrigger value="gecmis" disabled={!runs.data.length}>
            {t("Geçmiş")}
          </TabsTrigger>
          <TabsTrigger value="adaylar">
            {candidates.data?.length ? t("Adaylar ({{count}})", { count: candidates.data.length }) : t("Adaylar")}
          </TabsTrigger>
        </TabsList>
        <TabsContent value="sonuclar">
          {current && <RunReport assistantId={assistantId} run={current} runs={runs.data} />}
        </TabsContent>
        <TabsContent value="set">
          <CaseEditor key={cases.dataUpdatedAt} assistantId={assistantId} cases={cases.data} />
        </TabsContent>
        <TabsContent value="adaylar" className="flex flex-col gap-3">
          {accepted > 0 && (
            <div
              role="status"
              className="flex flex-wrap items-center justify-between gap-2 rounded-md bg-muted/50 p-3 text-[13px]"
            >
              <span>
                {t("{{count}} soru sete eklendi. Düzelmeyi görmek için değerlendirmeyi yeniden çalıştır.", {
                  count: accepted,
                })}
              </span>
              <Button
                size="sm"
                onClick={() => void startRun()}
                disabled={start.isPending || (runs.data[0] != null && isActive(runs.data[0]))}
              >
                <PlayIcon aria-hidden /> {start.isPending ? t("Başlatılıyor…") : t("Şimdi değerlendir")}
              </Button>
            </div>
          )}
          <CandidateList assistantId={assistantId} onAccepted={() => setAccepted((n) => n + 1)} />
        </TabsContent>
        <TabsContent value="gecmis">
          <RunHistory
            runs={runs.data}
            selected={runId}
            onSelect={(id) => {
              setSelected(id)
              setTab("sonuclar")
            }}
          />
        </TabsContent>
      </Tabs>
    </section>
  )
}

function RunBar({
  assistantId,
  draft,
  caseCount,
  latest,
  start,
  onStart,
  target,
  onTarget,
  repeats,
  onRepeats,
  environments,
}: {
  assistantId: string
  draft: EvalDraft | null
  caseCount: number
  latest?: EvalRun
  start: ReturnType<typeof useStartEvalRun>
  onStart: () => void
  target: EvalTarget
  onTarget: (t: EvalTarget) => void
  repeats: number
  onRepeats: (n: number) => void
  environments?: { test: number | null; production: number | null }
}) {
  const { t } = useTranslation()
  const cancel = useCancelEvalRun(assistantId)
  const active = latest && isActive(latest)

  return (
    <div className="flex flex-col gap-3 rounded-lg border bg-secondary/40 p-4">
      {active ? (
        <>
          <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
            <span className="font-medium">
              {latest.status === "queued"
                ? t("Sırada bekliyor…")
                : t("{{done}} / {{total}} cevap değerlendirildi", { done: latest.done, total: latest.total })}
            </span>
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={cancel.isPending}
              onClick={() => cancel.mutate({ assistantId, runId: latest.id })}
            >
              <SquareIcon aria-hidden /> {t("Durdur")}
            </Button>
          </div>
          <Progress
            value={latest.total ? Math.round((latest.done / latest.total) * 100) : 0}
            aria-label={t("Değerlendirme ilerlemesi")}
          />
          <p className="text-xs text-muted-foreground">
            {t("Arka planda sürüyor; sayfadan ayrılabilirsin. Soru başına yaklaşık bir dakika.")}
          </p>
        </>
      ) : (
        <div className="flex flex-wrap items-center gap-3">
          <Button type="button" onClick={onStart} disabled={start.isPending || caseCount === 0}>
            <PlayIcon aria-hidden /> {start.isPending ? t("Başlatılıyor…") : t("Değerlendirmeyi başlat")}
          </Button>
          {environments && (environments.test != null || environments.production != null) && (
            <label className="flex items-center gap-2 text-xs text-muted-foreground">
              {t("Hedef")}
              <select
                className="h-8 rounded-md border bg-background px-2 text-sm text-foreground"
                value={target}
                onChange={(e) => onTarget(e.target.value as EvalTarget)}
              >
                <option value="draft">{t("Taslak")}</option>
                {environments.test != null && (
                  <option value="test">{t("Test (v{{v}})", { v: environments.test })}</option>
                )}
                {environments.production != null && (
                  <option value="production">{t("Üretim (v{{v}})", { v: environments.production })}</option>
                )}
              </select>
            </label>
          )}
          <label className="flex items-center gap-2 text-xs text-muted-foreground">
            {t("Tekrar")}
            <select
              className="h-8 rounded-md border bg-background px-2 text-sm text-foreground"
              value={repeats}
              onChange={(e) => onRepeats(Number(e.target.value))}
              aria-describedby="tekrar-yardim"
            >
              {[1, 2, 3, 5].map((n) => (
                <option key={n} value={n}>
                  {n === 1 ? t("1 kez") : t("{{n}} kez", { n })}
                </option>
              ))}
            </select>
          </label>
          <span id="tekrar-yardim" className="sr-only">
            {t(
              "Aynı soru birkaç kez sorulur; bazen geçip bazen kalan (kararsız) sorular görünür. Token tekrar sayısıyla çarpılır."
            )}
          </span>
          <span className="text-xs text-muted-foreground">
            {caseCount === 0
              ? t("Önce soru setine soru ekle ve kaydet.")
              : target !== "draft"
                ? t("{{count}} soru · yayın sürümüyle", { count: caseCount })
                : draft
                  ? t("{{count}} soru · kaydedilmemiş ayarlarla", { count: caseCount })
                  : t("{{count}} soru · kayıtlı ayarlarla", { count: caseCount })}
          </span>
        </div>
      )}
      {(start.isError || cancel.isError) && (
        <p role="alert" className="text-sm text-destructive">
          {errorMessage(start.error ?? cancel.error)}
        </p>
      )}
    </div>
  )
}

function RunReport({ assistantId, run, runs }: { assistantId: string; run: EvalRun; runs: EvalRun[] }) {
  const { t } = useTranslation()
  const detail = useEvalRun(assistantId, run.id)
  const previous = previousDone(runs, run)
  const before = useEvalRun(assistantId, previous?.id ?? null)
  if (detail.isPending) return <LoadingSkeleton rows={3} />
  if (detail.isError) return <ErrorState error={detail.error} onRetry={() => detail.refetch()} />
  const d = detail.data
  const pct = numberFormat({ style: "percent", maximumFractionDigits: 0 })
  const delta = previous && d.run.status === "done" ? score(d.run) - score(previous) : null
  const status = STATUS[d.run.status] ?? STATUS.failed
  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-end gap-x-6 gap-y-3">
        <div className="flex flex-col">
          <span className="text-xs text-muted-foreground">{t("Başarı")}</span>
          <span className="text-3xl font-semibold tabular-nums">{pct.format(score(d.run))}</span>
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
          {delta != null && delta !== 0 && (
            <StatusBadge tone={delta > 0 ? "success" : "danger"}>
              {t("önceki koşuya göre {{delta}}", {
                delta: `${delta > 0 ? "+" : ""}${Math.round(delta * 100)}`,
              })}
            </StatusBadge>
          )}
        </div>
      </div>
      {d.run.error && (
        <p role="alert" className="text-sm text-destructive">
          {t("Koşu tamamlanamadı:")} {messageForCode(d.run.error)}
        </p>
      )}
      <p className="text-xs text-muted-foreground">
        {t(
          "Yerel geliştirmede aynı model hem cevaplar hem yargılar; sonuçları önizleme say. Sunucuda yargıç ayrı yapılandırılır."
        )}
      </p>
      <RunResults results={d.results} changes={changes(d.results, before.data?.results)} />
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
  const pct = numberFormat({ style: "percent", maximumFractionDigits: 0 })
  return (
    <ul className="flex flex-col divide-y rounded-lg border bg-card" aria-label={t("Geçmiş")}>
      {runs.map((r) => {
        const status = STATUS[r.status] ?? STATUS.failed
        return (
          <li key={r.id}>
            <button
              type="button"
              onClick={() => onSelect(r.id)}
              aria-current={r.id === selected ? "true" : undefined}
              className="flex w-full flex-wrap items-center gap-3 px-4 py-3 text-left text-sm outline-none hover:bg-secondary/50 focus-visible:ring-3 focus-visible:ring-ring/50 aria-[current]:bg-primary/5"
            >
              <span className="w-28 font-semibold tabular-nums">
                {r.status === "done" ? pct.format(score(r)) : `${r.done}/${r.total}`}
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
