import { queryOptions } from "@tanstack/react-query"

import { api, apiUpload } from "@/lib/api-client"
import type {
  EvalCandidate,
  EvalCase,
  EvalComparison,
  EvalDraft,
  EvalEstimate,
  EvalRecord,
  EvalRun,
  EvalRunDetail,
  EvalTarget,
} from "./types"
import { POLL } from "@/lib/query-timing"

/** Çalışan koşu varken liste ve ayrıntı kendini yeniler (arka plan işi, ADR-024). */
export const isActive = (run: Pick<EvalRun, "status">) => run.status === "queued" || run.status === "running"

const base = (assistantId: string) => `/assistants/${encodeURIComponent(assistantId)}/eval`

export const evalKeys = {
  cases: (assistantId: string) => ["evals", assistantId, "cases"] as const,
  runs: (assistantId: string) => ["evals", assistantId, "runs"] as const,
  run: (assistantId: string, runId: string) => ["evals", assistantId, "runs", runId] as const,
  compare: (assistantId: string, baseRun: string, otherRun: string) =>
    ["evals", assistantId, "compare", baseRun, otherRun] as const,
  estimates: (assistantId: string) => ["evals", assistantId, "estimate"] as const,
  estimate: (assistantId: string, repeats: number) => ["evals", assistantId, "estimate", repeats] as const,
  candidates: (assistantId: string) => ["evals", assistantId, "candidates"] as const,
  all: (assistantId: string) => ["evals", assistantId] as const,
}

export const casesQueryOptions = (assistantId: string) =>
  queryOptions({
    queryKey: evalKeys.cases(assistantId),
    queryFn: ({ signal }) => api.get<EvalCase[]>(`${base(assistantId)}/cases`, { signal }),
  })

export const runsQueryOptions = (assistantId: string) =>
  queryOptions({
    queryKey: evalKeys.runs(assistantId),
    queryFn: ({ signal }) => api.get<EvalRun[]>(`${base(assistantId)}/runs`, { signal }),
    refetchInterval: (query) => (query.state.data?.some(isActive) ? POLL.active : false),
    refetchIntervalInBackground: false,
  })

export const runQueryOptions = (assistantId: string, runId: string) =>
  queryOptions({
    queryKey: evalKeys.run(assistantId, runId),
    queryFn: ({ signal }) =>
      api.get<EvalRunDetail>(`${base(assistantId)}/runs/${encodeURIComponent(runId)}`, { signal }),
    refetchInterval: (query) => (query.state.data && isActive(query.state.data.run) ? POLL.active : false),
    refetchIntervalInBackground: false,
  })

/** Biten iki koşu, soru başına (IAK): `baseRun` eski, `otherRun` yeni. Hesap ve karar sunucuda. */
export const compareQueryOptions = (assistantId: string, baseRun: string, otherRun: string) =>
  queryOptions({
    queryKey: evalKeys.compare(assistantId, baseRun, otherRun),
    queryFn: ({ signal }) =>
      api.get<EvalComparison>(
        `${base(assistantId)}/compare?${new URLSearchParams({ base: baseRun, other: otherRun }).toString()}`,
        { signal }
      ),
  })

/** Yan yana koşunun süre ve token tahmini (iki kol birlikte) ve kalan günlük hak. */
export const estimateQueryOptions = (assistantId: string, repeats: number) =>
  queryOptions({
    queryKey: evalKeys.estimate(assistantId, repeats),
    queryFn: ({ signal }) => api.get<EvalEstimate>(`${base(assistantId)}/estimate?repeats=${repeats}`, { signal }),
  })

export const saveCases = ({ assistantId, cases }: { assistantId: string; cases: EvalCase[] }) =>
  api.put<EvalCase[]>(`${base(assistantId)}/cases`, { cases })

export const importCases = ({ assistantId, file }: { assistantId: string; file: File }) =>
  apiUpload<EvalCase[]>(`${base(assistantId)}/cases/import`, file)

/** Bağlı dokümanlardan aday sorular; KAYDETMEZ. Yerelde ~30–60 sn (tek model çağrısı). */
export const suggestCases = ({ assistantId, existing }: { assistantId: string; existing: string[] }) =>
  api.post<EvalCase[]>(`${base(assistantId)}/suggestions`, { existing })

export const startRun = ({
  assistantId,
  draft,
  target = "draft",
  repeats = 1,
}: {
  assistantId: string
  draft: EvalDraft | null
  target?: EvalTarget
  /** DG: set kaç kez koşsun (kararsız soruları görmek için) */
  repeats?: number
}) =>
  api.post<EvalRun>(`${base(assistantId)}/runs`, {
    ...(target !== "draft" ? { target } : draft ? { draft } : {}),
    ...(repeats > 1 ? { repeats } : {}),
  })

/** Yan yana koşu (IAK): formdaki ayar tabanla birlikte koşar. Form değişmemiş olsa da tanımı gider; dönen koşu
 * formunkidir. */
export const startPair = ({
  assistantId,
  ...body
}: {
  assistantId: string
  draft: EvalDraft
  base: EvalTarget
  repeats: number
}) => api.post<EvalRun>(`${base(assistantId)}/runs`, body)

/** Kayıt (ADR-047): soru kayıtlı taslakla bir kez çalışır (okumalar canlı, yazma kuru); senaryo önerir, KAYDETMEZ. */
export const recordCase = ({ assistantId, question }: { assistantId: string; question: string }) =>
  api.post<EvalRecord>(`${base(assistantId)}/record`, { question })

export const cancelRun = ({ assistantId, runId }: { assistantId: string; runId: string }) =>
  api.post<EvalRun>(`${base(assistantId)}/runs/${encodeURIComponent(runId)}/cancel`)

/** Değerlendirme adayları (ADR-036): kullanıcıların açıkça paylaştığı, maskeli soru + cevaplar. */
export const candidatesQueryOptions = (assistantId: string) =>
  queryOptions({
    queryKey: evalKeys.candidates(assistantId),
    queryFn: ({ signal }) => api.get<EvalCandidate[]>(`${base(assistantId)}/candidates`, { signal }),
  })

/** Adayı yöneticinin düzelttiği soru / beklenen cevapla sete ekler; güncel seti döner. */
export const acceptCandidate = ({
  assistantId,
  candidateId,
  evalCase,
}: {
  assistantId: string
  candidateId: string
  evalCase: EvalCase
}) => api.post<EvalCase[]>(`${base(assistantId)}/candidates/${encodeURIComponent(candidateId)}/accept`, evalCase)

export const dismissCandidate = ({ assistantId, candidateId }: { assistantId: string; candidateId: string }) =>
  api.post<void>(`${base(assistantId)}/candidates/${encodeURIComponent(candidateId)}/dismiss`)
