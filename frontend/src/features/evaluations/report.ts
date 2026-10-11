/** Değerlendirme raporu yardımcıları (saf, testli): puan, önceki koşuyla karşılaştırma, şablon. */
import { k } from "@/lib/i18n"
import { isAgentic } from "./agent-case"
import type { EvalCase, EvalResult, EvalRun } from "./types"

export type Change = "improved" | "regressed" | "same" | "new"

export const score = (run: Pick<EvalRun, "passed" | "total">) => (run.total ? run.passed / run.total : 0)

/** Önceki biten koşu (seçilenden eski olan ilk "done"); karşılaştırma için. */
export function previousDone(runs: EvalRun[], current: EvalRun): EvalRun | undefined {
  const older = runs.filter((r) => r.status === "done" && r.created_at < current.created_at)
  return older.sort((a, b) => b.created_at.localeCompare(a.created_at))[0]
}

/** Soru metnine göre eşleştirir (vaka kimliği kopyada korunur ama soru silinip yeniden eklenmiş olabilir). */
export function changes(current: EvalResult[], previous: EvalResult[] | undefined): Map<number, Change> {
  const before = new Map((previous ?? []).map((r) => [key(r.question), r.passed]))
  return new Map(
    current.map((r) => {
      const was = before.get(key(r.question))
      const change: Change = was === undefined ? "new" : was === r.passed ? "same" : r.passed ? "improved" : "regressed"
      return [r.position, change]
    })
  )
}

const key = (q: string) => q.trim().toLocaleLowerCase("tr").replace(/\s+/g, " ")

/** İçe aktarma şablonu: Excel'in Türkçe yerelinde açılsın diye ; ayraç ve UTF-8 BOM. */
export function templateCsv(headers: string[], example: string[][]): string {
  const cell = (v: string) => (/[;"\n]/.test(v) ? `"${v.replace(/"/g, '""')}"` : v)
  return "﻿" + [headers, ...example].map((row) => row.map(cell).join(";")).join("\r\n") + "\r\n"
}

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
