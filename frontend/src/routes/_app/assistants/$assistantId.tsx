import { createFileRoute } from "@tanstack/react-router"
import { z } from "zod"
import { WIZARD_STEPS } from "@/features/assistants/wizard-steps"
import { EVAL_TABS } from "@/features/evaluations/types"
import { AssistantPage } from "./-assistant/assistant-page"

const STEP_IDS = WIZARD_STEPS.map((s) => s.id)
const searchSchema = z.object({
  step: z.enum(STEP_IDS).optional().catch(undefined),
  /** Değerlendirme panelinin sekmesi (istatistikten "Adaylara bak", ADR-036) ve karşılaştırılan koşular (IAK) */
  tab: z.enum(EVAL_TABS).optional().catch(undefined),
  base: z.uuid().optional().catch(undefined),
  other: z.uuid().optional().catch(undefined),
})

export const Route = createFileRoute("/_app/assistants/$assistantId")({
  validateSearch: searchSchema,
  component: AssistantPage,
})
