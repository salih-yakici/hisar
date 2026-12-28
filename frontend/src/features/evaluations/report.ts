/** Değerlendirme raporu yardımcıları (saf, testli): puan, karşılaştırılacak koşular, satır kuralları. İki koşunun
 * farkını yalnız sunucu hesaplar (`eval/compare`, IAK). */
import { k } from "@/lib/i18n"
import { WEB_SEARCH_TOOL } from "@/lib/web-search/api"
import { isAgentic } from "./agent-case"
import type { EvalCase, EvalResult, EvalRun } from "./types"

export const score = (run: Pick<EvalRun, "passed" | "total">) => (run.total ? run.passed / run.total : 0)

/** Yan yana koşunun taban kolu (IAK): `run` formdaki ayarla koşan kolsa onunla birlikte koşan taban. */
export const baseArm = (runs: EvalRun[], run: Pick<EvalRun, "id"> | undefined) =>
  run && runs.find((r) => r.base_for_run_id === run.id)

/** Yeniden eskiye; yan yana iki kolun zamanı aynıdır, form kolu tabanından önce gelir. */
export const newestFirst = (runs: EvalRun[]) =>
  [...runs].sort(
    (a, b) => b.created_at.localeCompare(a.created_at) || Number(!!a.base_for_run_id) - Number(!!b.base_for_run_id)
  )

/** Karşılaştırılacak eski koşu: yan yana koşuda kendi taban kolu, değilse seçilenden eski ilk biten koşu. */
export function previousDone(runs: EvalRun[], current: EvalRun): EvalRun | undefined {
  const done = newestFirst(runs.filter((r) => r.status === "done"))
  return baseArm(done, current) ?? done.find((r) => r.created_at < current.created_at)
}

/** Karşılaştırılan koşular: seçim (URL) biten bir koşuysa o, değilse son iki biten koşu; iki koşu yoksa undefined. */
export function comparedRuns(runs: EvalRun[], selected: { base?: string; other?: string }) {
  const done = newestFirst(runs.filter((r) => r.status === "done"))
  if (done.length < 2) return undefined
  const pick = (id: string | undefined) => done.find((r) => r.id === id)
  const other = pick(selected.other) ?? done[0]
  const base = pick(selected.base) ?? previousDone(done, other) ?? done[0]
  return { done, base, other }
}

/** Tekrar seçenekleri (koşu çubuğu ve yan yana kurma) */
export const REPEATS = [1, 2, 3, 5] as const
export type Repeats = (typeof REPEATS)[number]
/** Seçim kutusunun değeri → tekrar seçeneği */
export const repeatsOf = (value: string) => REPEATS.find((n) => String(n) === value)
/** Tekrar → uyarısız en az soru: 20 puanlık fark yaklaşık 5 denemenin 4'ünde yakalanır (docs/planlar/DKD.md). */
export const ENOUGH_QUESTIONS: Record<Repeats, number> = { 1: 60, 2: 40, 3: 30, 5: 25 }

const MINUTE_MS = 60_000
/** Tahmini süre dakika olarak; bir dakikadan azı 1 yazılır. */
export const toMinutes = (ms: number) => Math.max(1, Math.round(ms / MINUTE_MS))

/** Koşunun ayar kaynağı: sürüm ya da taslak (çeviri anahtarı ve sürümü). */
export const runSource = (run: Pick<EvalRun, "target" | "version">) => ({
  label: run.target === "production" ? k("Yayındaki v{{v}}") : run.target === "test" ? k("Test v{{v}}") : k("Taslak"),
  v: run.version ?? "—",
})

type StepTree = { tool: string; steps?: StepTree[] }
const searched = (steps: StepTree[] | undefined): boolean =>
  (steps ?? []).some((s) => s.tool === WEB_SEARCH_TOOL || searched(s.steps))

/** Cevapta web araması kullanıldı mı (alt adımlar dahil; WA, TL kararı 4): sonuç zamanla değişebilir, rapor işaretler. */
export const usedWebSearch = (result: Pick<EvalResult, "steps">) => searched(result.steps)

const key = (q: string) => q.trim().toLocaleLowerCase("tr").replace(/\s+/g, " ")

/** Satır sorunları (sunucuyla aynı kural, satırın yanında gösterilir): sıra → çeviri anahtarı. */
export function rowProblems(
  cases: Pick<
    EvalCase,
    | "question"
    | "expected"
    | "must_include"
    | "refuse"
    | "expect_tools"
    | "forbid_tools"
    | "behavior"
    | "max_steps"
    | "max_tokens"
  >[]
) {
  const problems = new Map<number, string>()
  const seen = new Set<string>()
  cases.forEach((c, i) => {
    const q = key(c.question)
    if (!q) problems.set(i, k("Soru boş olamaz."))
    else if (seen.has(q)) problems.set(i, k("Bu soru listede iki kez var."))
    else if (!c.refuse && !(c.expected ?? "").trim() && (c.must_include ?? []).length === 0 && !isAgentic(c))
      problems.set(i, k("Beklenen cevap, olmazsa olmaz ifade ya da ajan beklentisi gerekli."))
    seen.add(q)
  })
  return problems
}
