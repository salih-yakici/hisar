import { createFileRoute } from "@tanstack/react-router"
import { CallsPage, searchSchema } from "./-analytics/calls-page"

export const Route = createFileRoute("/_app/analytics_/calls/")({
  validateSearch: searchSchema,
  component: CallsPage,
})
