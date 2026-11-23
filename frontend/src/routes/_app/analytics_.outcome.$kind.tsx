import { createFileRoute } from "@tanstack/react-router"
import { z } from "zod"
import { rangeSearch } from "@/features/analytics/range"
import { OutcomePage } from "./-analytics/outcome-page"

const searchSchema = z.object({
  range: rangeSearch,
  assistant: z.string().max(80).optional().catch(undefined),
})

export const Route = createFileRoute("/_app/analytics_/outcome/$kind")({
  validateSearch: searchSchema,
  component: OutcomePage,
})
