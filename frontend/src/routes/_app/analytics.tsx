import { createFileRoute } from "@tanstack/react-router"
import { AnalyticsPage, searchSchema } from "./-analytics/analytics-page"

export const Route = createFileRoute("/_app/analytics")({
  validateSearch: searchSchema,
  component: AnalyticsPage,
})
