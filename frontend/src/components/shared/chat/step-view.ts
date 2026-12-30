/** Araç adımı → ortak adım satırı (KAY, `StepRows`): başlık ve sonuç koşu ekranıyla ortak, girdi ve sonuç yalnız sohbette. */
import type { StepView } from "@/components/shared/step-rows"
import { withoutSummary } from "@/lib/answer-format"
import type { ChatStepRef } from "@/lib/chat/types"
import { k, translate } from "@/lib/i18n"
import { isRecord, lookup } from "@/lib/lookup"
import { splitTool } from "@/lib/tool-labels"
import { CLARIFY_TOOL, PLAN_TOOL, clarifyQuestions } from "./plan-card"
import { currentStep, failureLabel, stepLabel } from "./step-labels"
import type { DocumentNames } from "./step-labels"

const TITLES: Record<string, string> = {
  run_code: k("Kod çalıştırdı"),
  web_search: k("Web'de aradı"),
  search_documents: k("Doküman aradı"),
  get_document: k("Doküman okudu"),
  list_documents: k("Doküman listesine baktı"),
  calculate: k("Hesap yaptı"),
  create_presentation: k("Sunum hazırladı"),
  write_file: k("Dosya yazdı"),
  read_file: k("Dosya okudu"),
  list_files: k("Çalışma alanındaki dosyalara baktı"),
  search_tools: k("Araç aradı"),
  read_tool_result: k("Önceki araç sonuçlarına yeniden baktı"),
  current_time: k("Saate baktı"),
  remember_user: k("Belleğine not aldı"),
  propose_memory: k("Asistan belleğine not aldı"),
  remember: k("Görev belleğine not aldı"),
  recall: k("Görev belleğine baktı"),
  memory: k("Belleğe not için onay istedi"),
  skill: k("Skill yükledi"), // mühürlü ajan: skill ve bağlı sistem adı gelmez
  mcp: k("Bağlı sistemde işlem yaptı"),
  read_skill: k("Skill yükledi"), // sınıra takılan çağrı: hangi skill, asistan ya da alt görev olduğu adda yok
  sub_task: k("Alt görev açtı"),
  ask_assistant: k("Asistana sordu"),
  undefined_tool: k("Tanımsız araç"), // koşu kaydında: modelin uydurduğu ad yerine (sunucuda UNDEFINED_TOOL)
  [PLAN_TOOL]: k("Planı güncelledi"),
  [CLARIFY_TOOL]: k("Netleştirme sorusu sordu"),
}
const LANGUAGES: Record<string, string> = { python: "Python", javascript: "JavaScript", bash: "Bash" }
const GENERAL_TASK = "general"

export const connectedTool = (tool: string) => {
  const { system, tool: name } = splitTool(tool)
  return system ? `${system} › ${name}` : name
}

/**
 * Bağlı sistem olmayan onay kartları, tam adla (sunucuda `write_gate.py` INNER_CARDS): kurum "Plan" adlı bağlantı
 * açabilir. Araç adları ekranda yazılmaz.
 */
const INNER_APPROVALS: Record<string, "plan" | "memory"> = {
  "mcp:Plan/write_todos": "plan",
  "mcp:Belleğim/remember_user": "memory",
  "mcp:Asistan belleği/propose_memory": "memory",
}
export const innerApproval = (tool?: string | null) => lookup(INNER_APPROVALS, tool)
export const APPROVAL_TITLES = { plan: k("Plan onayı"), memory: k("Bellek notu onayı") } as const

/** Kullanıcının vazgeçtiği yazma: işlem yapılmadı. */
const declinedWrite = (s: { tool: string; ok: boolean; error?: string | null }) =>
  !s.ok && s.error === "rejected" && s.tool.startsWith("mcp:")

function declinedTitle(tool: string): [title: string, subject?: string] {
  const inner = innerApproval(tool)
  return inner ? [translate(APPROVAL_TITLES[inner])] : [translate("Yazma işlemi yapılmadı"), connectedTool(tool)]
}

/** Aracın yaptığı işin adı ve öznesi (skill, asistan, bağlı sistem); içerik yok. */
export function toolTitle(tool: string): [title: string, subject?: string] {
  if (tool.startsWith("skill:")) return [translate("Skill yükledi"), tool.slice(6)]
  if (tool.startsWith("sub_task:")) {
    const skill = tool.slice(9)
    return [translate("Alt görev açtı"), skill === GENERAL_TASK ? undefined : skill]
  }
  if (tool.startsWith("assistant:")) return [translate("Asistana sordu"), tool.slice(10)]
  if (tool.startsWith("mcp:")) return [translate("Bağlı sistemde işlem yaptı"), connectedTool(tool)]
  const title = lookup(TITLES, tool)
  return [title ? translate(title) : tool]
}

export const joined = (parts: (string | null | undefined | false)[]) => parts.filter(Boolean).join(" · ")

interface ToolOutcome {
  tool: string
  ok: boolean
  pending?: boolean | null
  empty?: boolean
  error?: string | null
  count?: number | null
  language?: string | null
  ms?: number | null
}

/** Satırın içeriksiz kısmı: ne yaptı, nasıl bitti, süresi. `reason`: hata nedeninin yazılışı ekrandan. */
export function toolView(s: ToolOutcome, steps: StepView[], reason: (error?: string | null) => string): StepView {
  const [title, subject] = declinedWrite(s) ? declinedTitle(s.tool) : toolTitle(s.tool)
  const code = s.tool === "run_code"
  const failed = !s.ok && !s.pending
  const about = [
    code && s.language ? (lookup(LANGUAGES, s.language) ?? s.language) : subject,
    steps.length > 0 && translate("{{count}} adım", { count: steps.length }),
    s.ok && !s.empty && s.count != null && translate("{{count}} kayıt", { count: s.count }),
  ].filter(Boolean)
  return {
    title,
    detail: joined([
      ...about,
      s.pending
        ? translate("onay bekliyor")
        : failed
          ? code && (s.error ?? "failed") === "failed"
            ? translate("hata döndü")
            : reason(s.error)
          : s.empty
            ? translate("sonuç boş")
            : (code || about.length === 0) && translate("başarılı"),
    ]),
    ms: s.ms,
    ...(failed && s.error !== "rejected" && { tone: "danger" as const }),
    ...(steps.length > 0 && { steps }),
  }
}

/** Girdiden satırda görünen alan; öteki araçlarda girdi satıra yazılmaz. */
const INPUTS: Record<string, readonly string[]> = {
  run_code: ["code"],
  web_search: ["query"],
  search_documents: ["query"],
  search_tools: ["query"],
  calculate: ["expression"],
  write_file: ["path"],
  read_file: ["path"],
  remember_user: ["note"],
  propose_memory: ["note"],
  create_presentation: ["title", "deck.title"],
}
/** Satırda görünen alanın yolu (ilk dolu olan); koşu ekranı da kullanır. Yoksa araca özgü alan yok. */
export function mainInputs(tool: string): readonly string[] {
  if (tool.startsWith("sub_task:")) return ["task"]
  if (tool.startsWith("assistant:")) return ["question"]
  if (tool.startsWith("skill:")) return ["file"]
  return lookup(INPUTS, tool) ?? []
}
const at = (value: unknown, path: string) =>
  path.split(".").reduce<unknown>((v, part) => (isRecord(v) ? v[part] : undefined), value)
/** Girdisi eş aralıklı yazılan araçlar: komut ve bağlı sisteme giden alanlar. */
export const isCode = (tool: string) => tool === "run_code" || tool.startsWith("mcp:")

const textOf = (value: unknown) => (typeof value === "string" ? value : JSON.stringify(value))

function whatOf({ tool, arguments: a }: ChatStepRef, documents?: DocumentNames): string | undefined {
  if (tool.startsWith("mcp:"))
    return Object.entries(a)
      .map(([name, value]) => `${name}: ${textOf(value)}`)
      .join("\n")
  if (tool === CLARIFY_TOOL)
    return clarifyQuestions(a.questions)
      .map((q) => q.question)
      .join("\n")
  if (tool === "get_document") return documents?.get(String(a.document_id ?? ""))
  const value = mainInputs(tool)
    .map((path) => at(a, path))
    .find((v) => v != null)
  return value == null ? undefined : textOf(value)
}

/** Platformun tarayıcısı (sunucuda `step_retention.py` BROWSER); kurumun `browser_` adlı kendi aracı değil. */
const BROWSER = "mcp:Web tarayıcısı/"
export const isBrowserTool = (tool: string) => tool.startsWith(BROWSER)

/** Sonucu gösterilen araçlar, saklananla aynı (docs/03): arama, alt koşu ve tarayıcı sayfasının metni canlıda da yok. */
const showsOutput = (tool: string) =>
  tool === "run_code" || tool === "calculate" || (tool.startsWith("mcp:") && !isBrowserTool(tool))

export function chatStepView(step: ChatStepRef, documents?: DocumentNames): StepView {
  const s = currentStep(step)
  const { language } = s.arguments
  const steps = (s.steps ?? []).map((c) => chatStepView(c, documents))
  const view = toolView(
    { ...s, language: typeof language === "string" ? language : null, ms: s.duration_ms },
    steps,
    failureLabel
  )
  const what = whatOf(s, documents)?.trim()
  const output = s.output && showsOutput(s.tool) ? withoutSummary(s.output).trim() : ""
  const result = s.found_titles?.length
    ? { label: translate("Bulunanlar"), text: s.found_titles.join("\n") }
    : output
      ? { label: translate("Sonuç"), text: output }
      : undefined
  return {
    ...view,
    // Katalogdaki okunur ad, onay ve kuru çalıştırma cümlesiyle; vazgeçilen yapılmış gibi yazılmaz
    ...(s.tool.startsWith("mcp:") && !declinedWrite(s) && { title: stepLabel(s) }),
    detail: joined([s.dry_run && translate("KURU"), view.detail, !s.ok && s.message && `“${s.message}”`]),
    ...(what && { what: { text: what, code: isCode(s.tool) } }),
    ...(result && { result }),
  }
}
