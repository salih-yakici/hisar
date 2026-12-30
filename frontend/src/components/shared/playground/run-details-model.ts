/** Koşu ayrıntısı (Playground): adımın türü, sonucu, süresi ve koşunun özeti; saf işlevler. */
import { PLAN_TOOL } from "@/components/shared/chat/plan-card"
import { isBrowserTool } from "@/components/shared/chat/step-view"
import type { ChatReply, ChatStepRef } from "@/lib/chat/types"

/** Saniye → 01:12 */
export function clock(seconds: number): string {
  const pad = (n: number) => String(n).padStart(2, "0")
  return `${pad(Math.floor(seconds / 60))}:${pad(seconds % 60)}`
}

export type StepKind = "plan" | "skill" | "code" | "documents" | "browser" | "write" | "system" | "agent" | "other"

const CODE_TOOLS = new Set(["run_code", "write_file", "read_file", "list_files"])
const DOCUMENT_TOOLS = new Set(["search_documents", "get_document", "list_documents"])

/** Bağlı sistemde yazma yalnızca onay ya da kuru çalıştırmayla bilinir (adımda yazma bayrağı yok). */
export function stepKind(step: ChatStepRef): StepKind {
  const tool = step.tool
  if (tool === PLAN_TOOL) return "plan"
  if (tool.startsWith("skill:") || tool === "read_skill") return "skill"
  if (CODE_TOOLS.has(tool)) return "code"
  if (DOCUMENT_TOOLS.has(tool)) return "documents"
  if (tool.startsWith("sub_task:") || tool.startsWith("assistant:")) return "agent"
  if (tool.startsWith("mcp:")) {
    if (step.pending || step.dry_run) return "write"
    return isBrowserTool(tool) ? "browser" : "system"
  }
  return "other"
}

export type StepOutcome = "ok" | "failed" | "pending" | "empty" | "rejected"

export function stepOutcome(step: ChatStepRef): StepOutcome {
  if (step.pending) return "pending"
  if (!step.ok) return step.error === "rejected" ? "rejected" : "failed"
  return step.empty ? "empty" : "ok"
}

/** 850 → "850 ms", 12400 → "12,4 sn" (tr-TR ayırıcısı çağıranın biçimleyicisinden). */
export function durationText(ms: number, seconds: (n: number) => string): string {
  return ms < 1000 ? `${ms} ms` : seconds(ms / 1000)
}

interface RunSummary {
  steps: number
  failed: number
  slowest: number
  durationMs: number | null
  promptTokens: number | null
  completionTokens: number | null
}

/** Alt asistan adımları dahil düz liste: sayım ve en yavaş adım bütün koşu üzerinden. */
function flatten(steps: ChatStepRef[]): ChatStepRef[] {
  return steps.flatMap((s) => [s, ...flatten(s.steps ?? [])])
}

export function runSummary(steps: ChatStepRef[], reply: ChatReply | null): RunSummary {
  const all = flatten(steps).filter((s) => s.tool !== PLAN_TOOL)
  return {
    steps: all.length,
    failed: all.filter((s) => !s.ok && s.error !== "rejected").length,
    slowest: Math.max(0, ...all.map((s) => s.duration_ms ?? 0)),
    durationMs: reply?.duration_ms || null,
    promptTokens: reply?.usage?.prompt_tokens ?? null,
    completionTokens: reply?.usage?.completion_tokens ?? null,
  }
}

interface StepFilter {
  failedOnly: boolean
  showPlan: boolean
}

/** Süzgeç üst düzeyde: alt asistanın adımları üst adımın içinde kalır; hatalı alt adım üst adımı da gösterir. */
export function filterSteps(steps: ChatStepRef[], filter: StepFilter): ChatStepRef[] {
  return steps.filter((s) => {
    if (!filter.showPlan && s.tool === PLAN_TOOL) return false
    if (!filter.failedOnly) return true
    return flatten([s]).some((x) => !x.ok && x.error !== "rejected")
  })
}

/** Girdiler okunur JSON; boşsa null (bölüm gösterilmez). */
export function argumentsText(step: ChatStepRef): string | null {
  const entries = Object.entries(step.arguments).filter(([k]) => !(step.tool === "run_code" && k === "code"))
  return entries.length > 0 ? JSON.stringify(Object.fromEntries(entries), null, 2) : null
}
