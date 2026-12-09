import { createFileRoute } from "@tanstack/react-router"

import { GuardrailsPage, searchSchema } from "./-guardrails/guardrails-page"

export const Route = createFileRoute("/_app/guardrails")({
  validateSearch: searchSchema,
  component: GuardrailsPage,
})
