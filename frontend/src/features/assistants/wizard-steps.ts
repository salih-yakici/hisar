/** Sihirbaz adımları (1.10.4): adım kimliği, adı ve çizdiği form alanları — doğrulama ve sunucu hatası alanın adımına
 * döner (schemas.ts'ten taşındı). */
import { k } from "@/lib/i18n"
import type { WizardValues } from "./schemas"

export const WIZARD_STEPS = [
  { id: "basics", label: k("Temel"), fields: ["template_slug", "name", "description"] },
  // Arama kipi Bilgi tabanı'nda (ATA K1); belge araçlarının yazdığı `tools` Yetenekler'de kalır: araç sınırı bütün
  // araçları sayar, hata Araçlar bölümünde açılır (teslim notu 3)
  { id: "knowledge", label: k("Bilgi tabanı"), fields: ["collection_ids", "retrieval_mode"] },
  {
    id: "capabilities",
    label: k("Yetenekler"),
    fields: [
      "tools",
      "skills",
      "mcp",
      "mcp_write",
      "mcp_write_connections",
      "code_exec",
      "code_network",
      "browser",
      "browser_read_only",
      "voice",
      "outcome",
      "api_write",
      "api_auto_tools",
      // Alt asistanlar bölümü (ATA K2): başka asistana sor ve işi alt görevlere böl tek yerde
      "delegates",
      "subtasks",
    ],
  },
  {
    id: "behavior",
    label: k("Davranış"),
    fields: [
      "model",
      "reasoning_effort", // Model'in yanında (RE)
      "temperature",
      "max_tool_calls",
      "context_keep_pct",
      "output_format",
      "system_prompt",
      "stream",
      "sampling",
      // Çalışma biçimi katı (SAS): çizildikleri adım; doğrulama ve gönderim hatası buraya döner
      "user_memory",
      "assistant_memory",
      "task_memory",
      // Plan bölümü (PY): mod, plan onayı ve iş akışı
      "plan_mode",
      "plan_approval",
      "workflow",
      // Koruma profili ve anlamsal denetim (KS): Davranış adımının sonunda
      "guard_profile",
      "semantic_guard",
      "guard_enabled",
    ],
  },
  { id: "evaluate", label: k("Değerlendir"), fields: [] },
  { id: "try", label: k("Dene ve yayınla"), fields: [] },
] as const satisfies readonly { id: string; label: string; fields: readonly (keyof WizardValues)[] }[]

export type WizardStepId = (typeof WIZARD_STEPS)[number]["id"]
