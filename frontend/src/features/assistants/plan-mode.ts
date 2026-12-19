import { planModeValues } from "@/lib/api-types.gen"
import { enumMap } from "@/lib/enum-map"
import { k } from "@/lib/i18n"

import type { Definition, PlanMode } from "./types"

/**
 * Plan modu ve iş akışı (PY, docs/07 › Planla-yürüt): sihirbazdaki seçenekler, varsayılanlar ve fark görünümündeki ad.
 * Değerler backend `PlanMode` ile aynı. `DEFAULT_PLAN_MODE` anahtarsız saklı tanımın modudur (anahtar yok = `off`;
 * sunucu saklı eski `planning: true`'yu `plan_mode: when_needed` olarak döndürür, K3); yeni asistanın modu sihirbazda
 * `NEW_ASSISTANT_PLAN_MODE` (K12).
 */
export const DEFAULT_PLAN_MODE: PlanMode = "off"
/** Boş sihirbazla kurulan yeni asistanın modu (kabul 1); saklı tanımın anlamını değiştirmez. */
export const NEW_ASSISTANT_PLAN_MODE: PlanMode = "when_needed"
/** İş akışı satırının en çok uzunluğu (backend `WORKFLOW_TEXT_MAX`); satır sayısı kurumun `plan_steps_per_run`'ı. */
export const WORKFLOW_TEXT_MAX = 200

/** Mod başına satır (S18); `rank` sihirbaz sırası (üretilen sıra kullanılmaz, `RETRIEVAL_MODES` deseni). */
const PLAN_MODE_ROWS = enumMap(planModeValues)<{ rank: number; label: string; help: string }>({
  off: {
    rank: 1,
    label: k("Kapalı"),
    help: k("Plan yapmaz; işi araçlarla doğrudan yürütür. İş akışı ve plan onayı kullanılmaz."),
  },
  when_needed: {
    rank: 2,
    label: k("Gerektiğinde"),
    help: k(
      "Çok adımlı işte önce planı çıkarır, adımları sırayla yürütür; basit soruda plan yapmaz. Plansız başlayan iş uzarsa plana geçer."
    ),
  },
  always: {
    rank: 3,
    label: k("Her zaman"),
    help: k("Her işte önce planı çıkarır, sonra adımları sırayla yürütür."),
  },
})

/** Sihirbazdaki seçenekler: değerlerden türer, `rank` sırasıyla (off, when_needed, always). */
export const PLAN_MODES = Object.freeze(
  planModeValues.map((value) => ({ value, ...PLAN_MODE_ROWS[value] })).sort((a, b) => a.rank - b.rank)
)

/** Modun okunur adı (fark görünümü; çeviri anahtarı); bilinmeyen değer olduğu gibi. */
export const planModeLabel = (mode: string) => PLAN_MODES.find((m) => m.value === mode)?.label ?? mode

/** Saklı tanımın modu: `plan_mode` varsa o, yoksa kapalı (eski `planning: true`'yu sunucu `when_needed` döndürür). */
export const storedPlanMode = (d: Pick<Definition, "plan_mode">): PlanMode => d.plan_mode ?? DEFAULT_PLAN_MODE

export type WorkflowRow = { text: string; required: boolean }

/** Saklı iş akışı → form satırları (yoksa boş). */
export const storedWorkflow = (d: Pick<Definition, "workflow">): WorkflowRow[] =>
  (d.workflow ?? []).map((w) => ({ text: w.text, required: w.required }))
