import { createFileRoute } from "@tanstack/react-router"
import { z } from "zod"
import { WIZARD_STEPS } from "@/features/assistants/wizard-steps"
import { AssistantPage } from "./-assistant/assistant-page"

const STEP_IDS = WIZARD_STEPS.map((s) => s.id)
const searchSchema = z.object({
  step: z.enum(STEP_IDS).optional().catch(undefined),
  /** Değerlendirme panelinde açılacak sekme (istatistikten "Adaylara bak", ADR-036) */
  tab: z.enum(["candidates"]).optional().catch(undefined),
})

export const Route = createFileRoute("/_app/assistants/$assistantId")({
  validateSearch: searchSchema,
  component: AssistantPage,
})
