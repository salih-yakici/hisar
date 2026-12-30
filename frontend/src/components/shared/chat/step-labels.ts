/** Araç adımının okunur adı ve hata nedeni: sohbet, deneme alanı, değerlendirme ve görev koşusu ortak. */
import type { ChatStepRef } from "@/lib/chat/types"
import { translate } from "@/lib/i18n"
import { isRecord } from "@/lib/lookup"
import { splitTool, toolText } from "@/lib/tool-labels"
import { CLARIFY_TOOL, PLAN_TOOL, clarifyQuestions, planItems } from "./plan-card"

/** Doküman kimliği → dosya adı (cevabın kaynaklarından): okunan dokümanın adı adımda görünsün. */
export type DocumentNames = ReadonlyMap<string, string>

/** Başarısız adımın nedeni (ADR-031): içerik ya da bağlı sistemin ham hatası gösterilmez. */
export function failureLabel(error: string | null | undefined): string {
  switch (error) {
    case "unreachable":
      return translate("ulaşılamadı")
    case "tool_error":
      return translate("sistem hata döndü")
    case "timeout":
      return translate("zaman aşımı")
    case "rejected":
      return translate("kullanıcı vazgeçti")
    case "policy_denied":
      return translate("kurum kuralı engelledi")
    case "auth_required":
      return translate("hesabın bağlı değil")
    default:
      return translate("başarısız")
  }
}
/** Eski koşuların kayıtlı adımları (EN; biten koşu değişmez): araç ve argüman adları eskisiyle gelir. */
const LEGACY_TOOLS: Record<string, string> = {
  kod_calistir: "run_code",
  dosya_yaz: "write_file",
  dosya_oku: "read_file",
  dosyalari_listele: "list_files",
  arac_ara: "search_tools",
  hatirla: "remember",
  hatirlananlar: "recall",
}
const LEGACY_ARGS: Record<string, string> = {
  kod: "code",
  dil: "language",
  yol: "path",
  sorgu: "query",
  soru: "question",
  dosya: "file",
}
export function currentStep(s: ChatStepRef): ChatStepRef {
  const tool = s.tool.startsWith("asistan:") ? `assistant:${s.tool.slice(8)}` : (LEGACY_TOOLS[s.tool] ?? s.tool)
  return {
    ...s,
    tool,
    arguments: Object.fromEntries(Object.entries(s.arguments).map(([k, v]) => [LEGACY_ARGS[k] ?? k, v])),
  }
}
export function stepLabel(step: ChatStepRef, documents?: DocumentNames): string {
  const s = currentStep(step)
  const a = s.arguments
  switch (s.tool) {
    case PLAN_TOOL: {
      const items = planItems(a.todos) ?? []
      return translate("Planı güncelledi ({{done}}/{{count}} tamam)", {
        done: items.filter((i) => i.status === "completed").length,
        count: items.length,
      })
    }
    case CLARIFY_TOOL: {
      const count = clarifyQuestions(a.questions).length
      return count > 0
        ? translate("Netleştirme için {{count}} soru sordu", { count })
        : translate("Netleştirme sorusu sordu")
    }
    case "remember_user":
      return translate("Belleğine not aldı: “{{note}}”", { note: String(a.note ?? "") })
    case "propose_memory":
      return translate("Asistan belleğine not aldı: “{{note}}”", { note: String(a.note ?? "") })
    case "memory":
      return translate("Belleğe not için onay istedi")
    case "run_code":
      return translate("Kod çalıştırdı ({{lang}})", { lang: String(a.language ?? "python") })
    case "write_file":
      return translate("Dosya yazdı: {{path}}", { path: String(a.path ?? "") })
    case "read_file":
      return translate("Dosya okudu: {{path}}", { path: String(a.path ?? "") })
    case "list_files":
      return translate("Çalışma alanındaki dosyalara baktı")
    case "search_documents":
      return translate("Dokümanlarda aradı: “{{query}}”", { query: String(a.query ?? "") })
    case "list_documents":
      return translate("Doküman listesine baktı")
    case "get_document": {
      const name = documents?.get(String(a.document_id ?? ""))
      const pages =
        a.page_from != null || a.page_to != null
          ? translate(" (s. {{from}}–{{to}})", { from: String(a.page_from ?? 1), to: String(a.page_to ?? "…") })
          : ""
      return name
        ? translate("“{{name}}” dokümanını okudu", { name }) + pages
        : translate("Bir dokümanın tamamını okudu") + pages
    }
    case "calculate":
      return translate("Hesapladı: {{expression}}", { expression: String(a.expression ?? "") })
    case "web_search":
      return translate("İnternette aradı: “{{query}}”", { query: String(a.query ?? "") })
    case "create_presentation": {
      // Sunum yapısı (`Deck`) argümanın kendisi ya da `deck` alanı; başlık yoksa genel etiket (SM)
      const title = a.title ?? (isRecord(a.deck) ? a.deck.title : undefined)
      return typeof title === "string" && title.trim()
        ? translate("Sunum hazırladı: “{{title}}”", { title: title.trim() })
        : translate("Sunum hazırladı")
    }
    case "search_tools":
      return translate("Araç aradı: “{{query}}” — {{count}} araç bulundu", {
        query: String(a.query ?? ""),
        count: s.count ?? 0,
      })
    case "read_tool_result":
      return translate("Önceki araç sonuçlarına yeniden baktı")
    case "current_time":
      return translate("Saate baktı")
    default:
      if (s.tool.startsWith("sub_task:"))
        return translate("Alt görev ({{skill}}): {{task}}", {
          skill: s.tool.slice(9),
          task: String(a.task ?? ""),
        })
      if (s.tool.startsWith("assistant:"))
        return a.question
          ? translate("Asistana sordu: {{name}} — “{{question}}”", {
              name: s.tool.slice(10),
              question: String(a.question),
            })
          : translate("Asistana sordu: {{name}}", { name: s.tool.slice(10) })
      if (s.tool.startsWith("skill:"))
        return a.file
          ? translate("Skill dosyasını okudu: {{name}} · {{file}}", { name: s.tool.slice(6), file: String(a.file) })
          : translate("Skill yüklendi: {{name}}", { name: s.tool.slice(6) })
      if (!s.tool.startsWith("mcp:")) return s.tool
      return mcpLabel(s)
  }
}
/** Bağlı sistem adımı: bilinen araçta okunur ad (tool-labels), yoksa "sistem · araç". */
function mcpLabel(s: ChatStepRef): string {
  const { system, tool } = splitTool(s.tool)
  const known = toolText(tool, s.arguments, s.pending || s.dry_run ? "act" : "done", s.catalog, s.title)
  const name = known ?? (system ? `${system} · ${tool}` : tool)
  if (s.dry_run) return translate("Kuru çalıştırdı (gerçek sisteme gitmedi): {{name}}", { name })
  if (s.pending) return translate("Onayını istedi: {{name}}", { name })
  return known ?? translate("Bağlı sistemi sorguladı: {{name}}", { name })
}
