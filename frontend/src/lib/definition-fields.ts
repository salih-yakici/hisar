/** Asistan tanımının alan adları (IAK): fark listesi, kurma ekranı ve yan yana sonuç aynı sözlüğü kullanır. Anahtarlar
 * üretilen `DefinitionIO` alanları + `collections`; karşılığı yazılmayan yeni alan derlemeyi kırar. */
import type { components } from "@/lib/api-types.gen"
import { k } from "@/lib/i18n"
import { lookup } from "@/lib/lookup"

export type DefinitionField = keyof components["schemas"]["DefinitionIO"] | "collections"

export const DEFINITION_FIELDS: Record<DefinitionField, string> = {
  system_prompt: k("Talimat"),
  model: k("Model"),
  temperature: k("Yaratıcılık (temperature)"),
  sampling: k("Gelişmiş"),
  reasoning_effort: k("Düşünme"),
  output_format: k("Çıktı biçimi"),
  stream: k("Akış"),
  tools: k("Araçlar"),
  max_tool_calls: k("Araç turu sınırı"),
  skills: k("Skill'ler"),
  mcp: k("Bağlı sistemler"),
  mcp_write: k("Onaylı yazma"),
  mcp_write_connections: k("Onaylı yazma"),
  api_write: k("API'de yazma"),
  api_auto_tools: k("API'de otomatik araçlar"),
  delegates: k("Alt asistanlar"),
  subtasks: k("İşi alt görevlere böl"),
  plan_mode: k("Plan modu"),
  plan_approval: k("Planı önce bana sor"),
  workflow: k("İş akışı"),
  collections: k("Bilgi tabanı"),
  retrieval_mode: k("Arama kipi"),
  context_keep_pct: k("Özetten sonra aynen kalan kısım (%)"),
  user_memory: k("Kullanıcı belleği"),
  assistant_memory: k("Asistan belleği"),
  task_memory: k("Görev belleği"),
  code_exec: k("Kod çalıştırma"),
  code_network: k("İnternete çıkabilir"),
  browser: k("Web tarayıcısı"),
  browser_read_only: k("Tarayıcıda yalnızca okuma"),
  guard_enabled: k("Koruma"),
  guard_profile: k("Koruma profili"),
  semantic_guard: k("Anlamsal denetim"),
  voice: k("Sesli görüşme"),
  outcome: k("Görüşme sonucu"),
}

/** Alan adının çeviri anahtarı; bilinmeyen alan (yeni sunucu değeri) ham adıyla. */
export const definitionFieldLabel = (field: string): string => lookup(DEFINITION_FIELDS, field) ?? field
